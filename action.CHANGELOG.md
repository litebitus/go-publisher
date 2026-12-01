# Action changelog

Each release is tagged `action/vX.Y.Z`, and its major tag, such as `action/v1`, moves to it.

## Unreleased

## v1.1.1 — 2026-12-01

- Installs go-publisher v0.1.1, whose `release --combine` runs with the parts in `dist/` whether or not the repo ignores it.

## v1.1.0 — 2026-12-01

- Installs go-publisher v0.1.0, which builds a release in parts with `release --part` and publishes it with `release --combine`.

## v1.0.3 — 2026-11-25

- Downloads onto runners: the symlink to a missing file is removed from the repo, which v1.0.2 still carried.

## v1.0.2 — 2026-11-25

- Downloads onto runners: the repo no longer carries a symlink to a missing file, which failed the runner's unpacking of the action.

## v1.0.1 — 2026-11-25

- Installs the go-publisher release it carries, the newest when the action is released; the `version` input is gone.

## v1.0.0 — 2026-11-25

- Installs the go-publisher release `version` names, checked against the release's checksums, and runs it with `args` in `workdir`.
