# Hermes Dev

Keep implementation, requested changes and acceptance on one Hermes Kanban card. The Python SDK loads the German workflow as `hermes-dev:workflow`, the `hermes_review` tool, Kanban hooks and request middleware together. The skill includes its project checklist and recovery instructions. No separate skill installation or planning agent is required.

## Before enabling

Use a dedicated named macOS profile with a matching board, Git worktrees and Hermes 1.1.0. Enable the kanban, skills and hermes_review toolsets. The installed policy template authorizes no boards and disables review submission. Copy scripts/review/policy.json from the installed plugin to `$HERMES_HOME/hermes-dev/policy.json` in the target profile. Set boards to a list containing only its name. Verify the configured Codex models and use a fresh session. Never enable two workflow versions together.

## Permissions and limits

- The plugin reads the active profile's policy and model cache, the matching local Kanban SQLite database in read-only mode, and Git worktree contents including nonignored new files. It relies on the Hermes 1.1 board layout and dispatcher session admission. Missing ownership evidence blocks review. Dedicated profiles can restrict manual Kanban transitions.
- Git runs locally with a temporary index and can write Git objects and invoke configured filters. Use trusted repositories. Attempt and handoff hashes persist in plugin data. The live acceptance proof stays in memory. An optional quota executable receives the profile name.
- Only enable review after approving the disclosure policy. A configured Claude Code CLI checks its own subscription and sends an approved packet to Anthropic. It includes the diff, Git identifiers, board and card identifiers, handoff, criteria and test evidence. This can spend quota. The packet hash confirms the bytes. It cannot establish human consent. Inspect the material independently. Secret detection is incomplete.
- Codex traffic follows Hermes provider settings. The plugin does not read credential stores or install background jobs. No telemetry or self-update. Operator scripts can run local tests, manage worktrees and locks, contact GitHub through gh, merge changes and monitor deployments if explicitly run. Installation and review never invoke the merge helper.
- The gate covers SDK tool calls in an enabled profile. Other clients, shell access, administrators and direct board edits are outside this boundary.

See the [operator handbook](https://github.com/culfin/hermes-dev/blob/main/docs/operations.md) for setup, approval, recovery and rollback.
