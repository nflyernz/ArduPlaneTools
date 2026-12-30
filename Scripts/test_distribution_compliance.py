"""Release evidence must bind artifacts and fail closed on absent material."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "compliance", Path(__file__).parents[1] / "Packaging/compliance.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
COMMIT = "a" * 40


def _fixture(root):
    def material(name, data):
        (root / name).write_bytes(data)
        return {"path": name, "sha256": hashlib.sha256(data).hexdigest()}

    platforms = {}
    for name in module.PLATFORMS:
        platforms[name] = {
            "artifact": material(name + ".bin", name.encode()),
            "inventory": material(name + ".json", json.dumps([{
                "name": "example", "version": "1", "licence": "MIT",
                "provenance": "source", "artifact_path": "example.py",
            }]).encode()),
        }
    return {
        "schema_version": 1,
        "source_commit": COMMIT,
        "blocker_status": {"resolved": True, "open": []},
        "review": {"status": "approved", "reviewer": "reviewer", "record": "record"},
        "platforms": platforms,
        "materials": {
            category: [material(category + ".txt", category.encode())]
            for category in module.CATEGORIES
        },
    }


def test_complete_evidence_validates_and_checked_in_status_blocks(tmp_path):
    assert module.validate(_fixture(tmp_path), tmp_path, COMMIT) == []
    status = json.loads((Path(__file__).parents[1] / "Packaging/compliance-status.json").read_text())
    assert module.validate(status, tmp_path, COMMIT)


@pytest.mark.parametrize("field", ["source_commit", "blocker_status", "review", "platforms", "materials"])
def test_missing_fields_fail_closed(tmp_path, field):
    manifest = _fixture(tmp_path)
    del manifest[field]
    assert module.validate(manifest, tmp_path, COMMIT)


def test_artifact_and_inventory_mismatch(tmp_path):
    manifest = _fixture(tmp_path)
    (tmp_path / "macos-arm64.bin").write_bytes(b"changed")
    (tmp_path / "windows-x64.json").write_bytes(b"[]")
    errors = module.validate(manifest, tmp_path, COMMIT)
    assert any("artifact checksum mismatch" in error for error in errors)
    assert any("inventory checksum mismatch" in error for error in errors)


def test_missing_materials_and_traversal(tmp_path):
    manifest = _fixture(tmp_path)
    manifest["materials"]["apt-source"] = []
    manifest["materials"]["notices"][0]["path"] = "../outside.txt"
    errors = module.validate(manifest, tmp_path, COMMIT)
    assert any("Missing apt-source" in error for error in errors)
    assert any("escapes evidence directory" in error for error in errors)


def test_unapproved_review_and_unresolved_blockers(tmp_path):
    manifest = _fixture(tmp_path)
    manifest["review"]["status"] = "pending"
    manifest["blocker_status"]["open"] = ["unknown provenance"]
    assert len(module.validate(manifest, tmp_path, COMMIT)) >= 2
