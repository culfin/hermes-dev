---
name: hermes-dev
description: Use when Hermes handles project chat, status, Kanban work, review, recovery or PR delivery.
version: 3.2.0
---
# Hermes Dev
Load hermes-dev:workflow once. One request, one card through fixes and acceptance. Use English names. Speak the user's language. Never bypass a denied tool, change policy or approve your own work.

## Project chat
- Status only, even with a brief. Resolve via kanban_list and read hermes_status(task_id). For ambiguity, truncation or blockers use kanban_show. Report evidence and next decision. Never start, resume or modify work for status.
- Check key, scope and path. Reuse an existing card. Set a stable idempotency_key even for blocked cards. For kanban_create match board, project and assignee to profile. Set workspace_kind=worktree, skills=["hermes-dev:workflow"], completion_contract=local-only, OWNER/REPO or exact PR URL. Include repo, base, scope, restrictions, tests and approval limits. Put approved, shareable outcomes on one line:
  acceptance={"A1":"Reject blank input","A2":"Calculate a valid total"}
- Open question? Start blocked, record the owner's explicit reply and complete criteria on this card. Check claims and blockers before kanban_unblock. Confirm with kanban_show. For labs, quotas, notifications or interruption read skill_view("hermes-dev:workflow", file_path="edge-cases.md"). Labs require initial_status=blocked, project="", absolute workspace_path and verified null project_id.

## Work
Use kanban_show. Check actual claim, branch, base, worktree, permissions and project rules. For new capabilities or dependencies compare local options (B). For architecture, security, infrastructure or major replacement also inspect primary sources, code, license and compatibility (C). Read project.md via skill_view. Record reuse_review before dispatch. Block unresolved risks. Skip research for routine fixes.
Verify the defect, make the smallest correction and run required checks from gate.md. Comment revision, files, results per ID and risks. Call kanban_request_review with metadata.base as full base commit. Stop after handoff.

## Independent review
Fresh session. Compare diff with every ID. Run hermes_verify(base, published_pr) once, omitting URL for local work. The results map from hermes_verify must cover every acceptance ID before hermes_review. Missing IDs block completion. UI PRs require local and matching preview tests. Never close drafts. On missing evidence, mismatch or CHANGES record the finding and kanban_request_changes on this card. Fixes need new verification and approval.
Preview hermes_review(base). Never substitute criteria. Inspect the complete packet including new files. Only the operator may run approve-review. Workers cannot self-authorize. After approval repeat with approved_sha256=packet. One Claude call must provide PASS with Acceptance and Correctness. On uncertain delivery, repeated unchanged failure or missing quota block without retry or paid fallback.
Comment PASS, model, revision, packet, claude_receipt and results. Only the reviewer may kanban_complete with metadata.packet_sha256 and metadata.claude_receipt. Include metadata.reuse_checked for B/C and metadata.published_pr for PR work with green required CI. Push, merge and deployment require separate approval. Never deploy automatically.
