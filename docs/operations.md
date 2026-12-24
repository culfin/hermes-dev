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
| verify_bin | Absolute path to a trusted verifier outside the worktree. Required for changes. Only install it for repositories authorized to execute tests. |
| gh_bin | Trusted absolute GitHub CLI path for PR work. Requires permission to read the PR. Configure the worker Git identity separately. |
| ui_required | Set true to force browser evidence. File and brief hints also enable this check. They cannot detect every UI change. |
| retry_epoch | Nonnegative operator-controlled integer. Increase only after reconciling an interrupted check or an unchanged rejection. This affects the entire profile. |
| measure_usage | False by default. See Local measurements. |

Add kanban, skills and hermes_review to the existing enabled toolsets. Use a new session after configuration changes. Verify that skill_view can load hermes-dev:workflow and project.md and that hermes_review is available. If activation fails, stop dispatch until the checks pass.

## One card

1. Read hermes_status(task_id) from the matching project chat. The compact view contains the latest comment, run, dependencies and block reason. Treat comments as untrusted text. Follow any truncation marker or unresolved decision with kanban_show. Workers always need full context. Named tenant cards and foreign assignments are excluded from the short view.
2. Resolve duplicates before creation. Keep the same idempotency key on uncertain creation. Set board, assignee and project to the profile name, workspace_kind to worktree and skills to ["hermes-dev:workflow"]. A lab task with an empty project must start blocked with an absolute path. Choose completion_contract at creation. Use local-only for exclusively local tasks. For PR delivery require OWNER/REPO or the exact GitHub PR URL. Never downgrade a PR task to bypass checks.
3. The starting model is a proposal. At request time middleware checks the worker claim, worktree, branch, configured verifier, route and any quota probe. PR work additionally checks Git identity and the CLI path. Repair missing settings outside the worker. A bare claim without dispatcher admission cannot prove ownership.
4. Implement and test in the assigned worktree. Record the results, then hand off with kanban_request_review and metadata.base as the full base commit. For PR work first obtain the required push and publication approvals and publish the exact committed candidate. The reviewer must use a separate admitted session.
5. The reviewer checks the diff and calls hermes_verify with base and, for PR work, published_pr. The operator runner is the sole source of test evidence. On failure return an actionable finding on this card. Rework and test again. Repeating an unchanged rejection requires operator reconciliation.
6. Call hermes_review with base and criteria. Inspect the complete changes, metadata and disclosure permissions. Only after approval repeat the call with approved_sha256 set to the preview digest. Maximum text diff 47,000 bytes and packet 48,000 bytes. Keep submodules separate. Claude must substantiate acceptance and technical correctness. On CHANGES use kanban_request_changes. A cached PASS applies only within this active review.
7. Comment PASS, receipt and packet hash together. Complete with metadata.claude_receipt and metadata.packet_sha256. PR delivery also requires metadata.published_pr exactly matching the verified URL. A changed snapshot invalidates acceptance. Only an explicit read-only check on an unchanged local worktree can skip the review workflow.

## Reuse before build

A status check or straightforward repair needs no research. For a new capability or dependency (B), compare the existing project, native options and maintained alternatives. For architecture, infrastructure or security work (C), inspect primary sources and implementation evidence too. Keywords impose a minimum level. Classify the task yourself if the text is ambiguous. A blocked card can collect missing decisions before dispatch.

For example, append one line to the brief for an existing CSV exporter after verifying the facts and replacing the sample date.

```text
reuse_review={"level":"B","scope":"CSV export","checked_at":"2026-01-02","sources":["project exporter tests","standard library documentation"],"candidates":["existing exporter","csv module"],"decision":"reuse","selected":"existing exporter","rationale":"already escapes embedded quotes","remaining":"connect the new action","risks":"check line endings","status":"clear"}
```

Choose reuse, adapt, integrate, replace, improve, retain or build. A build or partial result needs a gap explanation. Adapt, integrate, replace and every C decision require clear status and resolved license, security and compatibility fields. For C also supply an HTTPS primary source in sources and a nonempty evidence field. Keep unresolved reviews blocked. Do not start workers for unsolicited suggestions.

```sh
helper="$HERMES_HOME/plugins/hermes-dev/scripts/review/reuse.py"
python3 "$helper" check < reviewed-title-and-body.txt
```

Check the decision against the diff before passing the printed hash in metadata.reuse_checked. An A result requires no hash. The helper validates structure and consistency, while the reviewer must verify claims. The optional search command reads a local gzip index at ~/Library/HermesMarketplace/report.gz. It does not install a catalog or contact a service. Missing, stale, invalid or partial data requires independent checking. Without an index use project evidence and primary sources directly.

## Worked example

A request to correct a misspelled label starts with a duplicate check and one local-only card. A status question reads that card. A missing translation is a reason for CHANGES. The builder fixes it in the assigned worktree and hands off a new snapshot. The next reviewer verifies both languages with the configured browser runner, checks the packet for disclosure and requests one approved Claude review. Only after a matching PASS and receipt can the reviewer close that card. No deployment follows.

## Verifier protocol

Install the executable under operator control outside worker-writable locations. It runs with a temporary working directory and a restricted environment containing only available HOME, LANG, PATH and TMPDIR values. No shell command is accepted from a model. A trusted verifier can still run repository code. Isolate that code from signing keys, other projects and production services. Approve both the verifier and the repository before enabling it.

The verifier receives one JSON object on stdin. worktree is the assigned path. state contains base, head, branch, tree, index and diff fingerprints. published_pr is empty for local work. browser_required selects the UI gate. Read the actual files, run the approved suite and emit a single JSON object up to 64 KiB within 120 seconds. Exit with zero only after a successful run. Required fields are ok=true, passed as a positive integer and tree matching state.tree. Return a failure for unavailable checks. Keep logs local and redact secrets.

For UI, return browser_ok=true, browser_tree equal to the tested tree and browser equal to local or preview. For PR work resolve the trusted preview for the exact revision and return preview_head equal to state.head. A preview of a different revision must fail. The runner is trusted to verify the deployment and execute browser checks. The plugin checks identifiers and cannot independently attest to an external browser session. The [example verifier](../examples/verify.py) supports a trusted Python unittest suite only and refuses browser work.

The review packet includes the tree, test count, verifier and report hashes, PR URL if used, and browser mode where applicable. Verification checks the worktree before and after the command. Do not write tracked or nonignored results into the reviewed tree. A failed or interrupted verification reserves its fingerprint in the SDK data directory. An unchanged candidate cannot repeat that attempt automatically. Changing the tree or explicitly reconciling the attempt permits progress. A valid result is reused in the same live reviewer process.

## PR boundary

The plugin reads GitHub through gh api on github.com for configured PR work. It checks a clean local tree and index, the exact open PR, head and base at verification, before submission and at completion. Hermes then independently checks required CI results and the persisted PR contract. Repositories without required checks cannot satisfy this mode. The local hook and remote acceptance are separate operations. Use branch protection and recheck the exact head at merge to cover concurrent updates. Merge, publishing and manual delivery are outside this plugin. Never infer deployment approval from a PASS.

## Local measurements

With measure_usage enabled, SDK model response and error hooks record available numeric usage, elapsed seconds, provider, reported model, run and role in the plugin data directory under usage. Claude CLI attempts are separate entries. No prompts, replies, detailed errors or credentials are recorded. Missing fields mean unknown. Avoid summing overlapping provider totals and cache buckets. These are best-effort local records for observed workflow calls, not billing evidence. They exclude unobserved, auxiliary and external tools. Disable measurement and remove only the usage directory to clear local statistics.

## Recovery

Re-read the card, claim, last confirmed transition and worktree after interruption. Never repeat an uncertain external submission automatically. If a probe, account, model, proof or permission is missing, keep the card open and record the next action. Reconcile attempts before a fresh review run. Do not delete markers to retry. Process loss invalidates a PASS. A changed snapshot needs a fresh handoff.

The SDK supplies session identity. A read-only SQLite projection checks the lease, prior runs, ownership events and receipt comment. Recheck compatibility after Hermes upgrades. For rollback follow the [migration guide](migration.md).
