# Project rules

Read `docs/AGENT_HANDBOOK.md` before changing mission generation.

## Version every change

Owner instruction, 3 October 2026: every delivered change must increment the
application version using semantic versioning. Development and architecture
branches are included; do not retain a production version stamp on changed code.

- PATCH: fixes, data corrections, documentation corrections and compatible
  internal refactoring.
- MINOR: new backwards-compatible user capabilities.
- MAJOR: breaking public API, recipe/share-link or content contracts.

Each change batch must update `missiongen/__init__.py`, add its CHANGELOG entry
and update current version references. Separate delivered change batches get
separate versions. Never reuse a released version for different source/artifacts
or deploy changes under an older version. A future architecture milestone does
not postpone intermediate version bumps and does not by itself justify a major
version. Use explicit prerelease versions only if the release tooling supports
them; the current tooling uses X.Y.Z.

Run `scripts/release.sh X.Y.Z` for release artifacts and checks. Increment pack
content versions when generated mission content changes. Commit and push the
exact validated release, tag it, deploy it when authorized, and verify the
running version on every Fly machine. Keep source frozen while release checks
run. Save deployment evidence outside the versioned source tree.


## Release identity and User Manual review

Owner instruction, 3 October 2026: the title version, API version and User
Manual PDF cover must follow `missiongen.__version__`. Review `docs/USER_GUIDE.md`
for every release; update instructions when behavior, controls or user-visible
limitations change. Record the version, documentation impact, reviewed sections
and source hash in `docs/manual-release-review.json` before release generation.
An internal-only change may record that no prose update is needed, with a
reason. Do not stamp an unread manual as reviewed. The PDF is generated from
this Markdown source; do not maintain a separate prose copy in its renderer.

## Refresh from GitHub before pushing

Pull the current project branch from GitHub with `--ff-only` before every
push. Preserve local edits and reconcile divergent history before publishing.
Use the matching branch in `https://github.com/robgrady/DCS-Mission-Starter.git`.
Check out the latest Footnotes of History main branch separately and compare
the published page and data. Run `bash scripts/push_release.sh` on the clean
tagged release to perform both checks and push the branch and tag atomically.
Fly deployment still requires an explicit instruction.
