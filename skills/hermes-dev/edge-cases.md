# Edge cases

## Lab setup and isolated Git worktrees
Lege die Karte mit project="", workspace_kind=worktree, absolutem workspace_path und initial_status=blocked an. Vergleiche Pfad, Worktree und die ausdrücklich leere Projektbindung im Erstellungsereignis mit dem Laborauftrag. Bleibt ein Zweifel, halte die Karte gesperrt. Keine Produkte, öffentlichen Änderungen oder fremden Daten. Erst nach geprüfter Zuordnung entsperren. Der Worker prüft Zweig und Basis im zugewiesenen Worktree.

## Clarification and recovery
Bei fehlender Entscheidung Frage, Optionen und betroffene Aktion auf der Karte festhalten. Nur die Leitung ordnet die ausdrückliche Antwort zu. Weder ein neuer Status noch ein Kommentar eines anderen Workers ist eine Freigabe. Alte Läufe, Dateien und Tests vor dem Fortsetzen abgleichen. Nach einem Prozesswechsel braucht der Reviewer ein neues Urteil.

## Quotas and notifications
Ein fehlendes Modell, erschöpftes Kontingent oder unbestätigter Versand blockiert den Abschluss. Kein Anbieterwechsel und keine automatischen Mehrkosten. Bei einer automatischen Benachrichtigung nur die benannte Karte lesen, Lauf und Status abgleichen. Eine erneute Freigabe nach geänderter Basis oder geändertem Diff bezieht sich auf ein neues Paket.

## Handoff recovery
Vor jeder Wiederholung kanban_show neu lesen. Board, Karte, Run, Claim samt Ablauf, Rolle, letzten bestätigten Wechsel, Worktree, Basis, vollständigen Snapshot und vorgemerkte Route vergleichen. Eine vorgemerkte Route ist nur eine Absicht. Der Kurzprüfwert von check-evidence.py ersetzt weder Snapshot noch Paket-Hash.

- Bestätigtes review_requested oder changes_requested zum Run → nur berichten. Kein weiterer Aufruf, Kommentar oder Lauf.
- Eindeutig ausstehend und eigener gültiger Claim → bei unverändertem Stand und gültiger Freigabe ausschließlich den fehlenden Werkzeugaufruf mit identischen Eingaben wiederholen.
- Fremder oder abgelaufener Claim, neuerer Wechsel, Sperre oder Widerspruch → keine Aktion. Stand und nächsten Prüfpunkt melden. Keine direkten Reparaturen an der Datenbank.
- Der lokale Versandvermerk zeigt einen Versuch, kein Urteil. Bei unklarer Zustellung den Versand klären und bis dahin blockieren. Keine automatische Wiederholung. Nach Prozessverlust niemals ein altes PASS übernehmen. Vor einer neuen Übermittlung separaten Review-Lauf und Freigabe für das aktuelle Paket prüfen.
