# go-publisher

Builds and publishes releases of Go projects, monorepo modules on prefixed tags included. A fork of [GoReleaser](https://github.com/goreleaser/goreleaser) v2.20.3 by Carlos Alexandro Becker and contributors.

## Features

- Everything GoReleaser's open-source edition does: builds, archives, checksums, releases on GitHub, GitLab and Gitea, packages and package managers, container images, signing and SBOMs.
- A GoReleaser configuration works once it is named `.gopublisher.yml`: the same `version: 2` schema, with GoReleaser's `GORELEASER_*` environment variables named `GO_PUBLISHER_*`.
- `git.tag_prefix` releases a module from its own prefixed tags, such as `mock-module/v1.2.3`, beside the repository's other tags: the current and previous tags carry the prefix, and the version is the tag without it.
- A release can be built in parts, one per target on runners of its own, and published from one: `release --part` and `release --combine`.
- A GoReleaser Pro configuration runs with its Pro-only features ignored.

The design, the configuration and its versions are in [docs/design.md](docs/design.md).

## Usage

```sh
go install github.com/litebitus/go-publisher@<version>
```

```sh
go-publisher check
go-publisher release --snapshot --clean
go-publisher release --clean
```

In a GitHub Actions workflow, the action installs the go-publisher release it carries and runs it:

```yaml
- uses: litebitus/go-publisher@action/v1
  with:
    args: release --clean
  env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

A module in a monorepo, tagged `mock-module/vX.Y.Z`:

```yaml
version: 2
git:
  tag_prefix: mock-module/
builds:
  - dir: mock-module
```

## Published schemas

Every release attaches the configuration's JSON Schemas as assets, for a modeline to name:

| Schema | Asset | In the latest release |
|---|---|---|
| a minor | `go-publisher-v<major>.<minor>.schema.json` | [`go-publisher-v2.1.schema.json`](https://github.com/litebitus/go-publisher/releases/latest/download/go-publisher-v2.1.schema.json) |
| a major, as its newest minor | `go-publisher-v<major>.schema.json` | [`go-publisher-v2.schema.json`](https://github.com/litebitus/go-publisher/releases/latest/download/go-publisher-v2.schema.json) |

A configuration naming the newest 2.x never needs its modeline edited:

```yaml
# yaml-language-server: $schema=https://github.com/litebitus/go-publisher/releases/latest/download/go-publisher-v2.schema.json
version: 2
```

The schemas are in [schemas/](schemas), one file per minor, and what each minor adds is in [schemas/CHANGELOG.md](schemas/CHANGELOG.md).

[`yaml-dsl.yml`](yaml-dsl.yml) defines the configuration as a YAML DSL: copied into a repo's `yaml-dsl.yml`, it lets the [YAML DSL editor](https://github.com/litebitus/vscode-yaml-dsl-editor) check a `.gopublisher.yml` as it is written.

## Development

Go and Node build and test the repo.

| Target | Does |
|---|---|
| `make build` | runs the tests, then builds `bin/go-publisher` |
| `make install-tools` | installs the pinned tools the tests run, listed in `scripts/test-tools.json`, into `.tools/` |
| `make test` | the tool installer's tests, `go vet`, a `gofmt` check, the Go tests with the race detector and a coverage floor, and the schemas loaded in the YAML DSL standard's JavaScript reader, with `.tools/bin` on the `PATH` |
| `make test-action` | installs the go-publisher release the action carries, as the action does, on this machine, and runs its `check` |

A test that needs a tool fails when the tool is missing. Beside the tools `make install-tools` installs, a machine needs:

- Go, Rust with `rustup`, Python 3.12 or later, GnuPG and Docker, with its daemon running.
- On Linux, snapcraft, flatpak and flatpak-builder with the flatpak runtimes, alejandra and nixfmt. Their tests run only on Linux.

The `Test` workflow installs the same tools. Its own action, `.github/actions/test-tools-cache`, keeps each pinned tool in a cache entry of its own, keyed by the tool, its version and the platform, so a changed version downloads that tool alone.

### Releases

The `Release` workflow, dispatched by hand, computes the next version, stamps `CHANGELOG.md` and `schemas/CHANGELOG.md`, tags it, and publishes the archives and the schemas with go-publisher itself. The `Release Action` workflow releases the action on its own `action/vX.Y.Z` tags, from `action.CHANGELOG.md`.
