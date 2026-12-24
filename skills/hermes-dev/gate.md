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
Die Liste dient als Format für das Phasendokument. Bedingte Einträge nur bei zutreffendem Auslöser übernehmen. Tatsächlicher Diff und Projekttyp können zusätzliche Fachprüfung erfordern. Auth, Sicherheit und Daten im vollen Umfang prüfen, bei Migrationen Rückweg und Probelauf. Bei großen Änderungen Sicherheit und Leistung, bei UI zusätzlich Bedienbarkeit, Barrierefreiheit und Gestaltung prüfen. Nach Fixes Befund, Nachbarstellen und alle betroffenen Tests erneut prüfen. Gegenprüfungen im unabhängigen Codex-Review mit konkreten Ergebnissen belegen. Claude bleibt für Code verpflichtend und separat an den aktuellen Stand gebunden.
Jeder abgeschlossene Punkt enthält den Nachweis zum geprüften Stand. Für Tests pro Suite die tatsächlichen Zahlen angeben. Bei ausschließlich lokalen Testaufträgen keine externen Aktionen auslösen. Fehlende Pflichtbelege verhindern den Phasenabschluss.
