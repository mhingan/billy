# Versioning and deprecation

## Skills

Each Skill carries its own `metadata.version` (SemVer). Skills are versioned independently of the repository.

| Change | Bump |
|---|---|
| Typo, clarification, extra reference, new eval scenario | patch |
| New workflow step, new decision criteria, new script, changed output format that is backward compatible | minor |
| Scope change, renamed sections in the expected output, removed script or reference, changed activation intent | major |

The installer compares the installed version and file hashes with the source, and `billy doctor` reports available updates.

## Status lifecycle

`planned` -> `in-progress` -> `experimental` -> `stable` -> `deprecated`

- **planned / in-progress**: listed only in `catalog/planned.json`, not installable.
- **experimental**: passes all validation, but there is no published live-eval evidence yet.
- **stable**: as experimental, plus one maintainer review of technical correctness and a recorded live eval showing a non-negative delta on every scenario (see skill-quality-standard.md).
- **deprecated**: still installable. The description must name the replacement. Removal happens no earlier than the next minor release of the repository, and a changelog entry announces it.

Renaming a Skill is a deprecation of the old id plus a new Skill. Ids are never reused.

## Repository

The repository is tagged `vX.Y.Z`. Tooling changes that break CLI flags or the registry format are major. Releases are cut by maintainers
only. CI never publishes or pushes.
