# Migration and rollback

Version 3 changes the installation layout and qualified skill name. Save the previous version, settings and enablement state. Finish or safely block open work in its original profile. Do not rewrite existing cards or transfer receipts.

Test the [bundle](operations.md) in a separate named profile. Replace separate skill and legacy plugin installation steps with one pinned install. Move approved settings into a fresh profile policy using the current template. Review every field. The new card skill is hermes-dev:workflow. The worker request determines the effective route. Test synthetic rejection, correction, stale evidence and closure before adopting it.

For rollback, stop new dispatch in the test profile, preserve open work and run `hermes -p demo plugins disable hermes-dev` for the demo profile. Verify in a fresh session that hermes_review is absent. Leave the external policy and attempt records protected. Return to the original profile with its original version. Never assume a disabled plugin still guards completion.
