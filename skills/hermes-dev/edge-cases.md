# Edge cases

## Lab setup and isolated Git worktrees
Use synthetic data and a dedicated repository with no remotes. Set project="", workspace_kind=worktree, an absolute workspace_path and initial_status=blocked. Verify the creation event, path and null project binding before release. Never fall back to a real project or create a second card.

## Clarification and recovery
Record the question, options, scope and risks on the original card. Only the coordinator records the owner's explicit decision. Another worker or an unrelated comment cannot authorize an action. Compare the last run, files, tests, current blockers and valid claim before resuming.

## Quotas and notifications
On a missing model, exhausted subscription or uncertain delivery, keep the card open and identify the next decision. Never switch providers or incur automatic charges. A notification warrants reading the named card and checking its current run, without automatically starting work. A changed base or diff requires fresh approval.

## Handoff recovery
Read kanban_show again. Match board, card, run, claim expiry, role, confirmed transition, worktree, base and full snapshot. A proposed route is not proof of dispatch. A short checklist ID cannot replace the packet digest.

- For an already confirmed review_requested or changes_requested, report the result and stop.
- Retry only a demonstrably missing local transition with identical input, an active claim, unchanged state and valid approval.
- For conflicting facts or an expired or foreign claim, stop and report the next check. Never edit the database directly.
- A submission marker records an attempt. Reconcile uncertain delivery before another review. Process loss invalidates a prior PASS. Never clear a marker to retry. Check the operator's recovery decision and the current packet before any new submission.
