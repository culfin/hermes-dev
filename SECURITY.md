# Sicherheitsgrenzen

Dieses Plugin läuft mit den Rechten des lokalen Hermes-Benutzers. Installiere nur geprüften Code und beschränke die schreibberechtigten Konten. Bewahre Konfiguration und Plugin außerhalb der bearbeiteten Repositories auf.

- Ein Worktree trennt Arbeitsstände. Er isoliert keine Prozesse, Geheimnisse, Netzwerkverbindungen oder Git-Hooks. Nutze für fremde Repositories eine eigene abgesicherte Umgebung.
- Der Review kann den vollständigen Diff seit der angegebenen Basis einschließlich neuer, nicht ignorierter Dateien übertragen. Auch Kriterien, Tests, Zweig und Kartenmetadaten sind Teil des Pakets. Der einfache Musterfilter erkennt nur einige offensichtliche Risiken. Prüfe jede Freigabe und das gesamte Paket vor dem Versand. Bei vertraulichen Inhalten blockieren.
- Die Bestätigung per Paket-Hash belegt die Zuordnung zum Inhalt. Sie authentifiziert keine Person. Setze bei Bedarf eine zusätzliche organisatorische Freigabe vor die Übermittlung.
- Der Beleg gilt nur im prüfenden Prozess. Ein Hash ist keine digitale Signatur. Zwischen Git-Prüfung und Kartenabschluss besteht ein Zeitfenster. Halte andere Schreibzugriffe während des Reviews fern.
- Der Hook schützt den normalen Werkzeugpfad bei geladenem Plugin. Direkte Datenbankzugriffe, administrative Befehle, manuelle Statusänderungen und ein fehlendes Plugin sind außerhalb seiner Kontrolle.
- Das Modell prüft Text und kann Fehler übersehen. Lokale Tests, CI, Rechteprüfung und Rückweg bleiben erforderlich. Die Modellwahl ist eine Heuristik und keine Sicherheitsklassifikation.
- Aktiviere die Zweitmeinung erst nach Prüfung des Kontos, der Kostenlimits und der zulässigen Datenweitergabe. Aktive Mehrnutzung kann kostenpflichtig sein. Der Adapter prüft den Anmeldetyp, aber kein Restguthaben.

Melde Sicherheitsprobleme vertraulich an die Repository-Verantwortlichen. Keine Zugangsdaten, echten Karteninhalte oder Kundendaten in Issues, Beispielen oder Testdateien.
