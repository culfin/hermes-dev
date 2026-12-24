# Hermes Dev

Keep implementation, requested changes and acceptance on one Hermes Kanban card. The Python SDK loads the English workflow as `hermes-dev:workflow`, the `hermes_status`, `hermes_verify` and `hermes_review` tools, Kanban hooks and request middleware together. The skill includes its project checklist and recovery instructions. No separate skill installation or planning agent is required.

## Before enabling

Use a dedicated named macOS profile with a matching board, Git worktrees and Hermes 1.1.0. Enable the kanban, skills and hermes_review toolsets. The installed policy template authorizes no boards and disables review submission. Copy scripts/review/policy.json from the installed plugin to `$HERMES_HOME/hermes-dev/policy.json` in the target profile. Set boards to a list containing only its name. Verify the configured Codex models and use a fresh session. Never enable two workflow versions together.

Configure the 3.2 policy from its template. Set verify_bin to a trusted verifier outside the worktree. For PR work configure gh_bin and required CI checks. The reviewer uses hermes_verify before hermes_review. The chat can use hermes_status without starting a worker.

A 3.2 reviewer uses the card acceptance record and a trusted per-ID test report. Before sending a packet the operator must confirm its digest in an interactive terminal using scripts/review/operator_gate.py approve-review. Scoped approval files live in the profile under hermes-dev/approvals. A same-user shell can modify local files. Isolate untrusted workers. Optional offline issue selection and delivery checks never start a worker or dispatch changes.

## Permissions and limits

- The verifier is an operator-selected local executable. It receives the worktree path and revision data and may run repository code or contact an approved browser preview. PR checks use the configured gh CLI to read GitHub. Trust the repository and isolate the verifier. Only a manual operator decision can enable external submission. Opt-in measure_usage writes local numeric counters and model identifiers. No usage report leaves the machine through these hooks.

- The plugin reads the active profile's policy and model cache, the matching local Kanban SQLite database in read-only mode, and Git worktree contents including nonignored new files. It relies on the Hermes 1.1 board layout and dispatcher session admission. Missing ownership evidence blocks review. Dedicated profiles can restrict manual Kanban transitions.
- Git runs locally with a temporary index and can write Git objects and invoke configured filters. Use trusted repositories. Attempt and handoff hashes persist in plugin data. The live acceptance proof stays in memory. An optional quota executable receives the profile name.
- Only enable review after approving the disclosure policy. A configured Claude Code CLI checks its own subscription and sends an approved packet to Anthropic. It includes the diff, Git identifiers, board and card identifiers, handoff, criteria and test evidence. This can spend quota. The packet hash confirms the bytes. It cannot establish human consent. Inspect the material independently. Secret detection is incomplete.
- Codex traffic follows Hermes provider settings. The plugin does not read credential stores or install background jobs. No remote telemetry or self-update. Operator scripts can run local tests, manage worktrees and locks, contact GitHub through gh, merge changes and monitor deployments if explicitly run. Installation and review never invoke the merge helper.
- The gate covers SDK tool calls in an enabled profile. Other clients, shell access, administrators and direct board edits are outside this boundary.

See the [operator handbook](https://github.com/culfin/hermes-dev/blob/main/docs/operations.md) for setup, approval, recovery and rollback.
