"""Validate locally supplied release compliance evidence; never infer approval."""

import argparse
import hashlib
import json
import re
from pathlib import Path

PLATFORMS = ("macos-arm64", "windows-x64")
CATEGORIES = ("apt-source", "third-party-source", "build-scripts", "notices", "relink-instructions")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")


def _object(value, label, errors):
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object")
        return {}
    return value


def _file(root, value, label, errors):
    entry = _object(value, label, errors)
    relative, digest = entry.get("path"), entry.get("sha256")
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        errors.append(f"{label} needs a relative path")
        return None
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()) or target == root.resolve():
        errors.append(f"{label} escapes evidence directory")
        return None
    if not isinstance(digest, str) or not SHA256.fullmatch(digest):
        errors.append(f"{label} needs a SHA-256 checksum")
    if not target.is_file():
        errors.append(f"{label} missing: {relative}")
    elif isinstance(digest, str) and hashlib.sha256(target.read_bytes()).hexdigest() != digest:
        errors.append(f"{label} checksum mismatch: {relative}")
    return target


def validate(manifest, root, commit):
    errors = []
    manifest = _object(manifest, "manifest", errors)
    if manifest.get("schema_version") != 1:
        errors.append("Unsupported or missing schema version")
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit) or manifest.get("source_commit") != commit:
        errors.append("Source commit missing, malformed or mismatched")
    blockers = _object(manifest.get("blocker_status"), "blocker status", errors)
    if blockers.get("resolved") is not True or blockers.get("open") != []:
        errors.append("Compliance blockers are unresolved or status is missing")
    review = _object(manifest.get("review"), "review", errors)
    if review.get("status") != "approved" or not all(
        isinstance(review.get(key), str) and review[key].strip()
        for key in ("reviewer", "record")
    ):
        errors.append("Explicit approval, reviewer and review record are required")
    platforms = _object(manifest.get("platforms"), "platforms", errors)
    if set(platforms) != set(PLATFORMS):
        errors.append("Exactly two platform inventories are required")
    for name in PLATFORMS:
        platform = _object(platforms.get(name), name, errors)
        _file(root, platform.get("artifact"), f"{name} artifact", errors)
        inventory_path = _file(root, platform.get("inventory"), f"{name} inventory", errors)
        if inventory_path and inventory_path.is_file():
            try:
                inventory = json.loads(inventory_path.read_text())
            except (OSError, ValueError):
                errors.append(f"{name} inventory is invalid JSON")
                continue
            if not isinstance(inventory, list) or not inventory:
                errors.append(f"{name} inventory is empty")
                continue
            for item in inventory:
                if not isinstance(item, dict) or not all(
                    isinstance(item.get(key), str) and item[key].strip()
                    for key in ("name", "version", "licence", "provenance", "artifact_path")
                ):
                    errors.append(f"{name} inventory component is incomplete")
    materials = _object(manifest.get("materials"), "materials", errors)
    if set(materials) != set(CATEGORIES):
        errors.append("All required material categories must be present")
    for category in CATEGORIES:
        entries = materials.get(category)
        if not isinstance(entries, list) or not entries:
            errors.append(f"Missing {category} materials")
            continue
        for entry in entries:
            _file(root, entry, category, errors)
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    if not args.manifest.is_file():
        raise SystemExit("External release compliance manifest is missing")
    try:
        manifest = json.loads(args.manifest.read_text())
    except ValueError as exc:
        raise SystemExit(f"Invalid compliance manifest: {exc}") from exc
    errors = validate(manifest, args.manifest.parent, args.commit)
    if errors:
        raise SystemExit('\n'.join(errors))


if __name__ == '__main__':
    main()
