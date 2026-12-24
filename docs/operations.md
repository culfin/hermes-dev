# Operator handbook

## Isolated installation

Start with a clean, trusted Git checkout on macOS, Hermes 1.1.0 and an unused named profile and board called demo. Use a standard profile under the profiles directory of the local Hermes home. Check the [permissions](../skills/hermes-dev/README.md). Run from the repository root. This works before catalog admission.

```sh
hermes plugins manifest skills/hermes-dev --check
hermes plugins validate skills/hermes-dev --require-sdk --install-deps
hermes -p demo plugins install "file://$PWD#skills/hermes-dev" --ref "$(git rev-parse HEAD)" --enable
```

After catalog admission the equivalent install command is `hermes -p demo plugins install hermes-dev --enable`. Choose one installation method. Never install a second copy of the skill. In a shell scoped to the new profile, check HERMES_HOME before creating the configuration.

```sh
(
  set -eu
  case "${HERMES_HOME:-}" in */profiles/demo) ;; *) exit 1 ;; esac
  umask 077
  mkdir -p "$HERMES_HOME/hermes-dev"
  dest="$HERMES_HOME/hermes-dev/policy.json"
  test ! -e "$dest"
  cp "$HERMES_HOME/plugins/hermes-dev/scripts/review/policy.json" "$dest"
)
```

Keep all template keys. The policy must be a regular profile-local file. An absent, invalid or linked policy disables workflow authorization. Check the threshold, model aliases and absolute executable paths before dispatch. Have an operator edit it outside worker sessions.

| Key | Setting |
| --- | --- |
| boards | Use ["demo"] only for the matching profile and board. An empty list authorizes no workflow. |
| provider | Use openai-codex with the Hermes subscription provider. |
| routine, standard, review | Select available model IDs for small tasks, regular work and review. Verify access independently of the cache. |
| second, critical_second | Claude Code aliases sonnet or opus. Critical or large packets escalate. |
| quota_probe, quota_stop | Optional trusted absolute executable path. Accept the profile name as the only argument and print JSON such as {"windows":[{"percent":32}]}. Set a numeric threshold above 0 and at most 100. Every window must be below the threshold. An empty path disables this check. |
| claude_bin, review_enabled | Absolute trusted Claude Code executable and boolean permission for review submissions. Start disabled. Verify subscription, permissions and allowed data before enabling. |

Add kanban, skills and hermes_review to the existing enabled toolsets. Use a new session after configuration changes. Verify that skill_view can load hermes-dev:workflow and project.md and that hermes_review is available. If activation fails, stop dispatch until the checks pass.

## One card

1. Read existing work before creating anything. For status, report only. Clarify an incomplete brief on the card. Reuse an idempotency key on uncertain creation. Use the same board, assignee and project name, workspace_kind worktree and skills ["hermes-dev:workflow"]. A synthetic task with an empty project must start blocked with an absolute worktree path.
2. The creation hook selects a starting model. The llm_request middleware checks the active worker and applies model and reasoning effort for its role. Check the actual request when diagnosing routing. The initial card model remains unchanged. A manual claim without an owner_admitted event cannot establish authority.
3. Reproduce the issue, fix it and run local checks. Record evidence on the card. Request review with metadata.base set to the full base commit. The reviewer must be a different admitted session. Recheck the diff and tests independently.
4. Call hermes_review with base, criteria and tests. The first call returns state and a packet digest. Inspect the full changes and metadata separately, including new files. Require permission to disclose them. Repeat the same arguments with approved_sha256 set to that digest. Only text diffs up to 47,000 bytes and packets up to 48,000 bytes are accepted. Submodules require separate handling.
5. On CHANGES, record the finding and request changes on the same card. Fix, retest and hand off again. On PASS, record PASS, the receipt and the packet digest together in one comment. Use kanban_complete with metadata.claude_receipt and metadata.packet_sha256 in the same reviewer process after all agreed checks and integration. The read-only check exception requires an unchanged worktree and an explicit read-only check brief.
6. CI, merge and delivery remain separate decisions. Use repository-specific approval and capacity rules. Never treat a local PASS as green CI. Require manual deployment approval.

## Recovery

Re-read the card, claim, last confirmed transition and worktree after interruption. Never repeat an uncertain external submission automatically. If a probe, account, model, proof or permission is missing, keep the card open and record the next action. Reconcile attempts before a fresh review run. Do not clear markers to retry. Process loss invalidates a PASS. A changed snapshot needs a fresh handoff.

The SDK supplies session identity. A read-only SQLite projection checks the lease, prior runs, ownership events and receipt comment. Recheck compatibility after Hermes upgrades. For rollback follow the [migration guide](migration.md).
