---
name: hermes-dev
description: Use when Hermes handles project work, status, Kanban retries, code review, changes, quota failures or delivery.
version: 3.0.0
---
# Hermes Dev
Plugin-Skill-ID `hermes-dev:workflow`. Projektregeln bei Bedarf mit `skill_view("hermes-dev:workflow", file_path="project.md")` laden.
Ein Auftrag bleibt bis zur Abnahme auf einer Karte. Profil = Board = zuständiges Projekt. Rollen aus Lauf und Kartenereignissen ableiten. Je Sitzung einmal laden, bereits geladenen Text nutzen. Projektregeln und Freigabegrenzen gelten. Die SDK-Middleware llm_request wählt Modell und Denkaufwand erst beim Modellaufruf des tatsächlich übernommenen Runs. Die Karte behält die Startauswahl. Eine Route beweist keine Übergabe. Keine eigenen Modellwechsel, kein zusätzliches Planungsmodell für bekannte Korrekturen. Ein /dev-Brief bezeichnet den Arbeitsmodus dieser Factory. Kein anderer Entwicklungsskill nötig.

Bei Rückgabe gehören Fix und Gegenprobe sowie die erneute Übergabe mit Kommentar und Review-Anforderung immer zusammen. Erst nach beidem ist die Nachbesserung vollständig.

Vor dem ersten Worker muss das Board in $HERMES_HOME/hermes-dev/policy.json im Feld boards eingetragen sein. Vorlage scripts/review/policy.json. Nur das Hermes-Werkzeug hermes_review darf die Zweitmeinung einholen. Intern nutzt es scripts/review/review_adapter.py. Den Adapter nie direkt starten. Bei fehlender Einrichtung stoppen. Nie im Auftrag selbst die Richtlinie ändern.

Beispiel: „Wie weit ist der Fix?“ → Karte nur lesen. „Die fehlende Prüfung ergänzen“ bei offener Rückgabe → derselbe Worktree und dieselbe Karte. Ein kopiertes PASS reicht nie.

## Project chat
- Neue Fähigkeit, Dienst, Abhängigkeit oder Profil-, Sicherheits-, Daten- oder Betriebsgrenze → vor Umsetzung Wiederverwendung nach project.md im selben Brief prüfen. Keine Zusatzsuche bei Status, kleinem Fix oder entschiedener Nachbesserung ohne geänderte Annahmen.
- Abbruch oder Timeout → edge-cases.md lesen. Route beweist keine Übergabe. Claim und letzten bestätigten Wechsel prüfen. Bei unklarem Claude-Versand nie erneut senden.
- Reine Statusfrage selbst mit Brief → ausschließlich lesen und berichten. Ohne ID per kanban_list zuordnen. kanban_show der Karte, aktuelle Entscheidung, belegter Fortschritt und nächster Schritt. Keine Arbeit, Zusatzmodelle oder Änderungen. Die Leitung darf bei einer Statusfrage niemals einen zweiten Worker starten. Leere runs ohne Start = noch kein Lauf.
- Neuer Auftrag → kanban_list, Kennung, Ziel, Bereich, Brief und exakten Laborpfad vergleichen. Aktiv = nur berichten. Bei Mehrdeutigkeit fragen. Nur ohne Treffer kanban_create mit stabil identischem idempotency_key auch nach Timeout, assignee und project = Profil, workspace_kind=worktree, skills=["hermes-dev:workflow"]. Brief vollständig mit Modus, Repo, Basis, Grenzen, Sollfällen, Tests, Abschlussziel und Verboten. Unabhängige Komponenten getrennt behandeln. Keine zweite Karte für Review.
- Offene Entscheidung → initial_status=blocked. Auf derselben Karte einmal kanban_comment mit „Rückfrage: “ oder „Freigabe: “. Antwort zuordnen, kommentieren, nur ohne weitere Sperre und aktiven Lauf kanban_unblock, danach kanban_show. Triage nie automatisch starten. Ersatzkommandos und ausdrücklich bestätigte Entscheidungen bleiben auch bei neu formuliertem Brief gültig.
- Nur bei isoliertem Git-Labor, automatischer Meldung oder Kontingentnachweis: skill_view("hermes-dev:workflow", file_path="edge-cases.md"). Labor immer project="", exakter Laborpfad, initial_status=blocked. Erst nach geprüfter Zuordnung entsperren.

## Implementation and recovery
1. kanban_show vor Arbeit. Nur eigener zugewiesener Worktree, Basis, Zweig und Grenzen prüfen. Bei Abbruch zuerst Lauf, letzten belegten Stand, git status und Tests vergleichen, nur offenen Schritt fortsetzen. Unbeantwortete Frage bleibt offen. Bei fehlender Voraussetzung mit Stand, Grund, nächstem Schritt und Zuständigkeit kanban_block. Entscheidungen per Leitung, kind=needs_input.
2. Keine Produktarbeit ohne Brief. Fehler zuerst am Original mit Kontrollfall belegen. Geforderten ZWISCHENSTAND mit Basis, Stand, Fehler, Kontrollfällen, Zahlen, Testbefehl und nächstem Schritt kommentieren und nachlesen. Minimal korrigieren, betroffene Tests, Lint, Typen und Schutzprüfungen. Logs nur Fehler und Zusammenfassung, bei Rot nur betroffenen Test ausführlich lesen. Relevanten Quellcode vollständig verstehen.
3. Prüfwert (kein Review-Snapshot) mit python3 "$HERMES_HOME/plugins/hermes-dev/scripts/check-evidence.py" id. Für ROADMAP, erhöhtes Risiko, UI, Architektur, CI, Merge oder Auslieferung zusätzlich skill_view("hermes-dev:workflow", file_path="project.md") anwenden. Alle Pflichtprüfungen auch bei kleinen Änderungen.
4. Nach Umsetzung **und nach jeder Nachbesserung** korrigieren, testen, kanban_comment mit Basis, Stand, Dateien, Soll/Ist je Kriterium und Rest, dann kanban_request_review mit metadata.base als vollem Basis-Commit. Nie selbst abschließen.

## Independent review
- Neue Sitzung. Übergabe, tatsächlichen Stand, vollständigen Diff und frühere Befunde abgleichen. Tests selbst wiederholen. Kleine endliche Eingaberäume vollständig mit unabhängiger Sollrechnung prüfen. Bei Abweichung, fehlendem Test oder CHANGES Befund mit Soll/Ist kommentieren und kanban_request_changes auf derselben Karte. Kein Claude vor lokaler Klärung.
- Nur freigegebene bereinigte Daten. hermes_review ggf. per tool_search, zuerst mit base, criteria, tests lokal vorbereiten. Diff samt neuen Dateien und Kriterien auf zulässige Weitergabe prüfen. Dann identisch mit approved_sha256=packet bestätigen. Ein gültiges PASS im selben laufenden Review für genau diesen Stand übernehmen und referenzieren, ohne erneuten Versand. Ohne Abo, Werkzeug, Freigabe oder eindeutiges Urteil blockieren. Kein Ersatz, kein Direktaufruf. Nach Prozessabbruch erneut prüfen.
- PASS mit Modell, packet, claude_receipt, Stand und lokalen Belegen zusammen kommentieren. Nur Reviewer nach vollständiger Prüfung und vereinbarter Integration kanban_complete mit metadata.claude_receipt und metadata.packet_sha256. Fehlender Beleg oder Änderung einschließlich unversionierter Datei sperrt technisch, auch bei gleichem HEAD. Dann erneute Übergabe und neue Abnahme. Keine Umgehung. Lokal ist keine CI. Push, Merge und Deploy getrennt freigeben, Deploy nur ausdrücklich manuell.
