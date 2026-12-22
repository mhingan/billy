# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/) (see [docs/versioning.md](docs/versioning.md)).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added
- 26 initial Skills across 9 categories, all `experimental`, each with references, evals and (where useful) tested scripts.
- Roadmap of planned Skills in `catalog/planned.json`.
- Standard-library installer (`python3 billy`) with per-skill, per-category and explicit whole-library installs,
  dry-run, conflict detection, backups, managed-file-only removal, update and doctor.
- Validation (`validate_skills.py`), catalogue generation, static security audit, context-cost estimation,
  link checking and an opt-in live evaluation harness.
- CI workflow, issue and PR templates, contributor documentation.
