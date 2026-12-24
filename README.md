# hermes-dev

Ein Entwicklungsauftrag bleibt vom Projektchat bis zur Abnahme auf derselben Hermes-Kanban-Karte. Ein Worker setzt ihn in einem eigenen Git-Worktree um. Ein zweiter prüft die Änderung und holt für den aktuellen Stand eine unabhängige Claude-Zweitmeinung ein.

**Version 2.0.0 · Community-Projekt · MIT**
[Handbuch](docs/betrieb.md) · [Skill](skills/hermes-dev/SKILL.md) · [Modellregeln](skills/hermes-dev/scripts/abnahme/policy.json) · [Sicherheitsgrenzen](SECURITY.md)

## So benutzt du es

> Korrigiere im Testprojekt den Tippfehler „Tset“ in der README. Ändere ausschließlich diese Datei. Prüfe den exakten Inhalt und den Diff. Der bereinigte synthetische Diff ist für die Claude-Prüfung freigegeben. Nur lokal bis Done.

Hermes prüft zuerst, ob es dazu schon eine Karte gibt. Ist der Auftrag unklar, fragt die Leitung auf der Karte nach. „Wie weit bist du?“ liest den Status. Bei einem Befund geht dieselbe Karte zurück in die Umsetzung. Nach einer Korrektur werden Tests, Übergabe und Review wiederholt.

| Phase | Was passiert |
|---|---|
| Auftrag | Profil, Board, Zuständigkeit und Worktree prüfen |
| Umsetzung | Codex-Modell nach Umfang und Risiko wählen, Fehler reproduzieren und testen |
| Review | Frische Sitzung vergleicht Übergabe und tatsächliche Dateien |
| Zweitmeinung | Claude prüft das freigegebene Paket. Bei sensiblen Änderungen ist Opus vorgesehen |
| Abschluss | Der Hook prüft Sitzung, Kommentar, Paket und Dateibaum erneut |

## In einer Minute ausprobieren

Die folgenden Tests benötigen Python 3.9 oder neuer und Git unter `/usr/bin/git`. Sie laufen ohne Anmeldung und ohne externe Modellaufrufe.

```sh
git clone https://github.com/culfin/hermes-dev.git
cd hermes-dev
python3 -B -m unittest discover -s tests -v
```

Für den Betrieb gehören **Skill und Backend-Plugin** zusammen. Die öffentliche Fassung startet ohne freigegebene Boards und mit deaktiviertem Claude-Versand. Richte zuerst ein separates Testprofil nach dem [Handbuch](docs/betrieb.md) ein. Modellbezeichnungen sind Beispiele und hängen vom verfügbaren Katalog ab.

## Was ist enthalten?

- Der Skill enthält Arbeitsablauf, Sonderfälle und eine Checkliste. Ein separater Entwicklungsskill ist nicht erforderlich.
- Das Plugin steuert die Modellwahl und prüft Abschlüsse über den Hermes-Werkzeugpfad. Die Modellwahl benötigt keinen separaten Modellaufruf.
- Der lokale Adapter verwendet ein vorhandenes Claude-Code-Abo. Externe Anfragen können Kontingent verbrauchen.
- Lokale Prüfwerkzeuge unterstützen Phasen, Nachweise, Ressourcen und CI. Merge und Deployment benötigen eigene Freigaben und passende Projektkonfiguration.

Die Integration verwendet interne Hermes-Schnittstellen. Vor Updates zuerst im Labor testen. Die Offline-Tests simulieren Claude. Sie bestätigen weder ein Abo noch die fachliche Richtigkeit einer Anwendung.

## Lizenz

[MIT](LICENSE). Die übernommenen Prüfwerkzeuge stammen aus [claude-skills-public](https://github.com/culfin/claude-skills-public/tree/main/dev). Der zugehörige [Lizenzhinweis](skills/hermes-dev/scripts/LICENSE) bleibt erhalten.
