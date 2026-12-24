# Hermes Dev

Hermes Dev 3.0.0 is a community plugin candidate for macOS. One pinned installation provides a Kanban workflow, risk-based model selection and a Claude review gate. A status question reads the existing card. A rejected review returns the same card to its worktree. A changed snapshot invalidates acceptance.

Read the [permissions and limitations](skills/hermes-dev/README.md) before installation. The workflow text is in German. The SDK and tool identifiers are English. This package is independent of any standalone development skill.

## Try it offline

Use the Python environment of Hermes 1.1.0 with Git available. Run from a clean Git checkout. The bundle test installs the committed revision into a temporary home. It uses synthetic data, simulated dispatcher admission, a local Claude test double and no provider calls. Run in an offline sandbox.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tests/integration/bundle.py
```

[Operations](docs/operations.md) · [Migration from 2.0](docs/migration.md) · [Security](SECURITY.md) · [MIT license](LICENSE)
