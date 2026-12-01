# go-publisher

go-publisher builds and publishes releases of Go projects. It is a fork of [GoReleaser](https://github.com/goreleaser/goreleaser) v2.20.3, the open-source edition, and keeps its configuration format, so an existing GoReleaser configuration releases as it did once it is named `.gopublisher.yml`.

It adds what a monorepo needs: a module is released from its own prefixed tags, beside the repository's other tags. The configuration is checked against its version's JSON Schema before anything runs.

## Concepts

| Term | Meaning |
|---|---|
| tag | the git tag a release is made from |
| tag prefix | the text a module's tags start with, such as `mock-module/` |
| version | the tag without its prefix and its `v`, such as `1.2.3` |
| format version | the configuration format a configuration is written in, and its schema's version |

## Configuration

The configuration is `.gopublisher.yml`, or the file `--config` names; `init` writes `.gopublisher.yml`. It keeps GoReleaser's:

- `version: 2`, the format a configuration states.
- Its environment variables, prefixed `GO_PUBLISHER_` in place of `GORELEASER_`, such as `GO_PUBLISHER_CURRENT_TAG`.

A configuration is YAML 1.2. Anchors and aliases are read; the merge key `<<` belongs to YAML 1.1 and is an ordinary key, so a configuration that writes one is refused.

A GoReleaser Pro configuration, one that states `pro: true`, is read with its Pro-only fields ignored.

## Validation

A configuration is checked against the schema of the format version it states before it is decoded:

- `version: 2` is checked against the newest 2.x schema.
- Every problem is reported at once, each at its file, line and column, with the lines around it.
- A field the schema does not define is a problem, and a near name is suggested.
- A configuration that does not state `version: 2` is not checked: it is warned about, naming the version go-publisher reads, and refused when it does not decode.
- A Pro configuration is not checked: its Pro-only fields are not in the schema.

## Versions

The configuration format and go-publisher carry separate versions. The format's version is the schema's, `schemas/go-publisher-v<major>.<minor>.schema.json`, and go-publisher's version is the release.

| Change | Format version | go-publisher version |
|---|---|---|
| a breaking format change | a new major | a new major |
| an additive format change, such as a new field | a new minor | a new minor |
| go-publisher's code only | none | a new patch |

| Format version | Holds |
|---|---|
| 2.0 | GoReleaser v2.20.3's format |
| 2.1 | 2.0 and `git.tag_prefix` |

- A minor's schema is a file of its own, frozen once released.
- A configuration states a major; it is read as that major's newest minor.
- Each release attaches every minor's schema, and each major's as its newest minor, so a modeline naming `go-publisher-v2.schema.json` follows the newest 2.x.
- `schemas/CHANGELOG.md` records what each minor adds and the release that first shipped it.

`yaml-dsl.yml` defines the configuration as a YAML DSL, for the [YAML DSL editor](https://github.com/litebitus/vscode-yaml-dsl-editor) and every reader of the [YAML DSL standard](https://github.com/litebitus/yaml-dsl-spec).

## Tag prefix

`git.tag_prefix` names the prefix of the tags a module is released from:

- The current tag is a tag at HEAD that starts with the prefix, or else the nearest such tag before HEAD.
- The previous tag is the nearest tag before the current one that starts with the prefix.
- The version is the tag without the prefix and its `v`: `mock-module/v1.2.3` is `1.2.3`.
- `.Tag` and `.PreviousTag` hold the tags whole, so the release is created on `mock-module/v1.2.3` and its download addresses name that tag.
- With no tag starting with the prefix, the run is refused, naming the prefix.
- Without `tag_prefix`, every tag is the project's.

## Release in parts

A release can be built in parts, one per target on runners of its own, and published from one, so its targets build at the same time:

| Command | Runs | Does |
|---|---|---|
| `release --part` | once per target | builds and packages one target, the one `TARGET` names or else the runner's, into `dist/<target>/` with that part's `metadata.json` and `artifacts.json`, and publishes nothing |
| `release --combine` | once, with every part in `dist/` | reads the parts' artifacts, makes what spans the targets, and publishes the release |

- A part makes its target's binaries, archives, Linux packages and makeself, snap and flatpak bundles. The combine makes the changelog, the source archive, SBOMs, checksums, signatures, package manager manifests and container images.
- The combine refuses a `dist/` with no part, a directory in it that is not a part, a part made from another tag or commit, a file a part lists but does not hold, and two parts holding a release file of the same name.
- `--part` refuses `universal_binaries`, which join several targets' binaries.
- `--combine` does not take `--clean`, which would remove the parts.
- Files in the dist directory leave the git state clean: they are go-publisher's own output, and the combine starts with the parts there.

## Distribution

- Binaries for Linux and macOS, `amd64` and `arm64`, attached to each release.
- `go install github.com/litebitus/go-publisher@<version>`.
- The `Release` workflow runs the `Test` workflow first, and tags and publishes only when it passes.

### GitHub Action

`action.yml` installs the go-publisher release it carries, checked against the release's `checksums.txt`, and runs it with `args` in `workdir`.

| Concern | The action |
|---|---|
| tags | `action/vX.Y.Z`, apart from go-publisher's own `vX.Y.Z`; its major tag, such as `action/v1`, moves to each release |
| changelog | `action.CHANGELOG.md` |
| go-publisher release | the newest go-publisher release when the action is released, stamped into `action.yml` |
| release | the `Release Action` workflow runs the `Test Action` workflow, stamps the changelog and the go-publisher release, tags, publishes a GitHub Release that is never the repo's latest, and moves the major tag |
| tests | the Linux tests must pass; the macOS test never fails a job, and a macOS test that fails, gets no runner within 3 minutes or has not finished in time is a warning, in `Test Action` and in the action's release alike; `make test-action` runs the action's install on the local machine |

## TODO

- A `merge` macro, as the YAML DSL standard defines it: a DSL definition whose function table declares the macro, and a loader that reads the expanded document, so a configuration merges a map into another.
- Remove Windows support: the winget, Chocolatey and Scoop publishers and the `windows` build target.
- `changelog.paths`, so a module's changelog lists only the commits that touch its paths.
