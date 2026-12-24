# Hermes Dev

Hermes Dev 3.0.0 is a community plugin candidate for macOS. One pinned installation provides a Kanban workflow, risk-based model selection and a Claude review gate. A status question reads the existing card. A rejected review returns the same card to its worktree. A changed snapshot invalidates acceptance.

Read the [permissions and limitations](skills/hermes-dev/README.md) before installation. The workflow text is in German. The SDK and tool identifiers are English. This package is independent of any standalone development skill.

## Install from GitHub

Use a fresh named profile on macOS with Hermes 1.1.0 or later. Set HERMES_DEV_SHA to the full 40-character commit you have reviewed. The command installs the plugin and its skill together.

```sh
hermes -p demo plugins install 'culfin/hermes-dev#skills/hermes-dev' --ref "${HERMES_DEV_SHA:?Choose a reviewed commit}" --enable
```

Follow the [profile setup](docs/operations.md) before starting a worker. No board or external review is authorized by default. Load `hermes-dev:workflow` and enable the `hermes_review` toolset alongside `kanban` and `skills`. Never install the standalone 2.0 skill in the same profile.

## Try it offline

Use the Python environment of Hermes 1.1.0 with Git available. Run from a clean Git checkout. The bundle test installs the committed revision into a temporary home. It uses synthetic data, simulated dispatcher admission, a local Claude test double and no provider calls. Run in an offline sandbox.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tests/integration/bundle.py
```

[Operations](docs/operations.md) · [Migration from 2.0](docs/migration.md) · [Security](SECURITY.md) · [MIT license](LICENSE)
