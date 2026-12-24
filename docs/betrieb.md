# Handbuch · hermes-dev 2.0

## 1. Was du brauchst

Die Anleitung richtet sich an Betreiber eines Hermes-Agent mit Projektprofilen und Kanban-Workern. Erprobt mit der in Hermes 1.1.0 enthaltenen Laufzeit auf macOS. Der Skill nutzt interne APIs wie `hermes_cli.kanban_db` und das Hook-System. Andere Versionen können abweichen. Erforderlich sind Python, Git unter `/usr/bin/git`, getrennte Git-Worktrees und ein Codex-Anbieter mit passenden Modellkennungen. Für echte Reviews brauchst du eine lokal installierte und angemeldete Claude-Code-CLI. Für optionale GitHub-Helfer brauchst du zusätzlich die GitHub CLI und eine passende Projektkonfiguration.

Der Projektchat koordiniert die Arbeit. Das Backend wählt ein Modell bei der Anlage und legt bei jeder Übergabe die Route für den nächsten Worker fest. Der Implementierer übergibt den Stand, eine neue Sitzung wiederholt die lokalen Prüfungen und fordert Claude zur unabhängigen Beurteilung auf. Nur ein erfolgreicher Review des aktuellen Stands erlaubt den Abschluss über das geschützte Werkzeug.

## 2. In einem Testprofil installieren

Lege ein isoliertes Profil mit einem gleichnamigen Board an. Im Beispiel heißt es `demo`. Verwende für den ersten Test ausschließlich erfundene Daten. Verwende ein unbenutztes Profil ohne konkurrierende Aufgaben. Sichere dessen Konfiguration. Aktiviere die Erweiterung erst nach lokaler Prüfung.

Die folgenden Befehle laufen aus der Wurzel des geklonten Repositories. Sie kopieren den Skill in das bestehende Testprofil und verknüpfen das Backend. Die Installation bricht bei einer bestehenden Belegung ab. Bei abweichendem Profilort passe die erste Zeile an.

```sh
(
  set -eu
  profile="$HOME/.hermes/profiles/demo"
  test -f "$profile/config.yaml"
  test -d skills/hermes-dev/scripts/abnahme
  skill="$profile/skills/hermes-dev"
  plugin="$profile/plugins/claude-abnahme"
  for path in "$skill" "$plugin"; do
    test ! -e "$path" && test ! -L "$path" || exit 1
  done
  mkdir -p "$profile/skills" "$profile/plugins"
  cp -R skills/hermes-dev "$skill"
  ln -s "$skill/scripts/abnahme" "$plugin"
)
```

Bearbeite die **installierte Kopie** von `scripts/abnahme/policy.json`. Setze `boards` auf `["demo"]`. Der Name muss zum Profil, Board und zuständigen Worker passen. Verwende je Profil eine eigene Kopie. Wähle nur tatsächlich verfügbare Modellkennungen. Lasse `review_enabled` für die Offline-Tests auf `false`.

Ergänze die bestehende Konfiguration des Profils. Die folgenden YAML-Listen zeigen die benötigten Einträge. Behalte vorhandene Einträge und Werkzeuggruppen für Dateien, Terminal, Git und Tests. Ersetze keine ganzen Listen.

```yaml
plugins:
  enabled:
    - claude-abnahme
platform_toolsets:
  cli:
    - kanban
    - skills
    - hermes_abnahme
```

Lade das Plugin über die in deiner Hermes-Version verfügbare Plugin-Verwaltung im betreffenden Profil neu. Öffne eine frische Projektsitzung. Kontrolliere das geladene Plugin sowie die Verfügbarkeit von `hermes_abnahme` in einem Kanban-Worker. Das Werkzeug ist absichtlich auf Worker beschränkt. Ein bereits gestarteter Prozess kann ältere Einstellungen behalten. Teste eine gesperrte Laborkarte und prüfe vor dem Entsperren, ob `model_override` und `provider_override` gesetzt sind. Bleiben die Felder leer, prüfe die Plugin-Aktivierung im Projektchat.

## 3. Modellwahl und Kosten

| Einstellung | Bedeutung |
|---|---|
| `boards` | Freigegebene Profilnamen. Standardmäßig leer |
| `provider` | Der Worker-Pfad unterstützt `openai-codex` |
| `routine` | Kleine Korrekturen und erste einfache Nachbesserung |
| `standard` | Allgemeine und anspruchsvolle Aufgaben |
| `review` | Unabhängige Hermes-Prüfung in einer neuen Sitzung |
| `second`, `critical_second` | Claude-Aliase `sonnet` und `opus` |
| `quota_probe`, `quota_stop` | Optionales lokales Prüfprogramm und Auslastungsgrenze in Prozent |
| `claude_bin` | Absoluter Pfad zur vertrauenswürdigen Claude-CLI |
| `review_enabled` | Ausdrücklicher Schalter für die externe Prüfung |

Bei fehlendem Routine-Modell im Profilkatalog verwendet das Plugin das Standardmodell. Das Denkbudget der ersten Sitzung stammt aus dem Profil. Risiko, Diff-Umfang und wiederholte Rückgaben beeinflussen die Folgeroute. Bei der zweiten Rückgabe wird das Denkbudget erhöht. Die konkrete Wortliste steht in [routing.py](../skills/hermes-dev/scripts/abnahme/routing.py).

Ohne `quota_probe` findet keine Vorabprüfung des Codex-Kontingents statt. Ein konfiguriertes Programm erhält den Profilnamen als einziges Argument und muss innerhalb von sechs Sekunden mit Status null einen JSON-Wert wie `{"windows":[{"percent":37}]}` liefern. Fehler, leere Fenster oder ein Wert ab der Grenze blockieren die Auswahl. Verwende nur ein eigenes geprüftes Programm außerhalb des Worktrees.

## 4. Claude kontrolliert freischalten

1. Prüfe mit `command -v claude` den Installationsort und mit `claude auth status --json` lokal die Anmeldung. Im Log oder auf der Karte dürfen keine Zugangsdaten stehen. Die CLI muss mit ihrem Standardkonto eine unterstützte persönliche Anmeldung melden.
2. Prüfe Aboregeln, Mehrnutzung und Datenfreigabe. Die öffentliche Variante verwendet ein einzelnes Konto. Sie rotiert keine Konten. Ein nicht erreichbares oder erschöpftes Konto lässt die Prüfung offen.
3. Setze `claude_bin` auf den absoluten Programmpfad und `review_enabled` auf `true`. Lade die Erweiterung im Testprofil neu. Diese Einstellung ersetzt keine Freigabe zur Übermittlung konkreter Inhalte.
4. Der Reviewer ruft ausschließlich `hermes_abnahme` auf. Zuerst übergibt er `base`, `criteria` und `tests`. Der erste Aufruf erzeugt lokal den Paket-Hash. Prüfe vollständigen Diff, Kriterien, Testangaben und Metadaten auf zulässige Weitergabe. Erst der identische zweite Aufruf mit `approved_sha256` sendet das Paket an Claude. Ohne Freigabe bleibt die Karte gesperrt.

Der Adapter übergibt das Paket per Standardeingabe, ohne Projektwerkzeuge und in einem leeren Arbeitsordner. Die CLI muss die Modellnutzung für die gewählte Modellfamilie und ein begründetes PASS oder CHANGES zurückgeben. Textpakete sind auf 48.000 Byte begrenzt. Binäränderungen, Submodule und zu große Diffs erfordern Klärung. Nichts abschneiden.

## 5. Durchlauf prüfen

Beginne mit dem [Beispielauftrag](../README.md). Prüfe auf der Karte nacheinander folgende Punkte.

1. Gleiche Kennung und dasselbe Ziel erzeugen nur eine aktive Karte. Eine Statusfrage verändert weder die Karte noch den Arbeitsstand.
2. Die Umsetzung erfolgt im zugewiesenen Worktree. Die Übergabe enthält den vollständigen Basis-Commit in `metadata.base`. Das Plugin erfasst Zweig, HEAD, Index, Dateibaum und Diff.
3. Eine getrennte Review-Sitzung prüft die Kriterien und wiederholt die Tests. Bei fehlender Testabdeckung folgen Kommentar und Rückgabe auf derselben Karte. Nach jeder Korrektur beginnt eine neue Review-Runde.
4. Ein PASS wird mit Modell, Paket-Hash, Beleg und lokalen Ergebnissen kommentiert. Zum Abschluss übergibt der Reviewer `metadata.claude_receipt` und `metadata.packet_sha256`. Eine neue, nicht ignorierte Datei nach PASS muss den Abschluss verhindern.
5. Prüfe bei einem Prozessabbruch zuerst aktuellen Lauf, Worktree und offene Aktion. Die Wahl der nächsten Route und der Statuswechsel sind zwei getrennte Schreibvorgänge. Bei einem abgebrochenen Übergang beides kontrollieren. Für den neuen Review ist eine frische Abnahme erforderlich.

## 6. Integration, Updates und Rückweg

Die Installation richtet keine automatischen GitHub-Aktionen, Merges oder Deployments ein. Bestimme das Abschlussziel im Auftrag. Für externe Integration zuerst Rechte, Projektregeln, CI, Auslieferungsfreigabe und Rückweg klären. Die optionalen Helfer in `scripts` haben eigene Voraussetzungen. Prüfe vor dem Einsatz deren Hilfe und die projektspezifische CI-Konfiguration. Der Abschluss-Hook erzwingt die Claude-Bindung, keine fachliche oder organisatorische Freigabe.

Für ein Update zuerst den neuen Stand in einem separaten Profil testen. Sichere Skill-Kopie, lokale Policy und Profilkonfiguration. Stelle bei Problemen die vorherige Fassung und Konfiguration in einem freien Wartungsfenster wieder her. Zur Deinstallation erst offene Karten sichern und aktive Worker regulär beenden lassen. Deaktiviere das Plugin, entferne ausschließlich die eigene Verknüpfung und die installierte Kopie und stelle die vorherige Profilauswahl wieder her. Kontrolliere anschließend den Zustand in einer frischen Sitzung.

[Hinweise zu Datenschutz und technischen Grenzen](../SECURITY.md)
