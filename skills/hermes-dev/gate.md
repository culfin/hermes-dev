## Gate Checklist

```markdown
## Quality Gate — Phase N: <Name>
<!-- tier: small|large — <reasons from gate-tier.py> -->

<!-- Step A, always -->
- [ ] Diff review
- [ ] Spec checker
<!-- Step A, conditional -->
- [ ] Security review
- [ ] Tech-Stack Review: Next.js docs
- [ ] Tech-Stack Review: <stack id>  <!-- one per matching stack except `nextjs` -->
- [ ] Performance review
- [ ] Accessibility review
- [ ] Taste pre-flight
- [ ] UX review
- [ ] Polish review
- [ ] Design check
- [ ] Second opinion: codex diff
<!-- Steps B and C, only when Step B ran -->
- [ ] Fix review
- [ ] Security review — final
- [ ] Similar-bugs scan
- [ ] Second opinion: codex fix
<!-- Step D and closing, always; Build and E2E: not for `@type: docs` with a `*.md`-only diff (Phase Types) -->
- [ ] Typecheck + lint + tests
- [ ] Base run
- [ ] Production Build
- [ ] E2E Tests
- [ ] Gate summary (docs/gates/phase-N.md)
- [ ] Gate commit
```

**Skipped is closed, never passed.** Only Taste pre-flight, UX review, Polish review and Tech-Stack Review items may be closed as `skipped: <reason>` when an optional source is unavailable.
Use conditional entries only when applicable. The diff and project type can require additional checks. Review access controls, security and data handling. Rehearse migrations and rollback. Cover performance for large changes and usability, accessibility and design for UI changes. After fixes, revisit the finding, nearby cases and affected tests. Record concrete independent results and actual counts for each suite. Claude review stays bound to the current revision. Missing mandatory evidence prevents closure. Local tasks authorize no external delivery.
