# Release compliance evidence

Publication remains blocked by `compliance-status.json` and the release upload
gate. Diagnostic workflow builds remain available. The checked-in status is an
unresolved baseline; a release-specific manifest must be supplied externally
under `release-candidate/COMPLIANCE-MANIFEST.json`, avoiding a source-commit
self-reference. Previous beta manifests and intended exclusions cannot establish
the current binaries' contents.

For each release, prepare a directory containing a release-specific manifest,
the exact APT source archive (including build scripts), dependency source archives,
modifications, notices and LGPL replacement/relink instructions. Large archives
belong in release assets rather than Git. Each component records name, exact
version, applicable licence, provenance and materials (relative path and SHA-256).
The manifest must bind the exact source commit, both binary SHA-256 hashes,
both platform-specific component inventories, all five material categories,
an explicit resolved blocker status and a documented approval review.
Run `python Packaging/compliance.py <manifest> --commit <release commit>`.

The current validator checks local evidence integrity only. Inventory completeness,
legal option selection and source sufficiency require review; passing this check
alone is not a compliance certification. Reconcile both native manifests including
the PYZ archive, native libraries, Qt plugins and data before clearing blockers.

Reuse THIRD-PARTY-NOTICES.md and the 29 December audit. pymavlink's COPYING
does not cover all file licences; match GPL/LGPL source headers and generated
dialect provenance. Qt PDF cannot inherit a generic Qt GPLv3 choice. Prefer
permitted GPLv3 options where source supports them, otherwise retain LGPL
requirements. Obtain release-matched PDFium notices/source, CPython/OpenSSL
notices and pyserial source licence. For lxml establish libiconv linkage and
provide static relink inputs if necessary. Test replacing LGPL libraries and
ad-hoc signing the modified macOS app before release approval.

Proposed assets: existing binaries plus compliance manifest, notice bundle,
APT source archive and third-party corresponding-source archives with hashes.
Do not upload a source URL list as a substitute for matching source materials.
Automatic source acquisition/upload is deferred until these provenance blockers
are resolved. The release workflow deliberately fails after validation until it
can upload the exact verified binaries and compliance materials together.
Historical assets are untouched.
