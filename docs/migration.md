# Migration and rollback

## From 3.1 to 3.2

Use a fresh isolated profile. Retain the previous pin and approved configuration. Finish or safely block old work before switching. Never migrate active claims, approval records or existing proofs. Update the verifier, configure exact test references and check interactive approval in the same reviewer run. Rehearse both rejection and success. Do not cut over if an application runner or approval channel is unavailable. Restore the previous package and its matching policy together for rollback.

## From 3.0 to 3.1

Keep the previous pin and private policy. Finish or safely block open work in the original profile. Test 3.1 in a fresh profile and create its policy from the new template. A 3.0 policy lacks required keys and disables the workflow. Set verify_bin, gh_bin where required, ui_required, retry_epoch and measure_usage. Review every setting before enabling submission. The review tool no longer accepts test text. Use hermes_verify first. Validate one failure and a fresh pass in a disposable worktree.

To roll back, stop dispatch in the test profile and disable the plugin. Return to the 3.0 pin and its original profile and policy. Do not copy receipts, retry state or active cards across versions.

## From 2.0

Version 3 changes the installation layout and qualified skill name. Save the previous version, settings and enablement state. Finish or safely block open work in its original profile. Do not rewrite existing cards or transfer receipts.

Test the [bundle](operations.md) in a separate named profile. Replace separate skill and legacy plugin installation steps with one pinned install. Move approved settings into a fresh profile policy using the current template. Review every field. The new card skill is hermes-dev:workflow. The worker request determines the effective route. Test synthetic rejection, correction, stale evidence and closure before adopting it.

For rollback, stop new dispatch in the test profile, preserve open work and run `hermes -p demo plugins disable hermes-dev` for the demo profile. Verify in a fresh session that hermes_review is absent. Leave the external policy and attempt records protected. Return to the original profile with its original version. Never assume a disabled plugin still guards completion.
