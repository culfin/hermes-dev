# hermes-dev

Entwickle ausschließlich mit synthetischen Testdaten. Keine produktiven Profile, Datenbanken, Kontoanmeldungen oder absoluten Rechnerpfade einchecken. Teste Änderungen am Plugin in einem isolierten Hermes-Profil und führe `python3 -B -m unittest discover -s tests -v` aus.

Bewahre die Trennung von Umsetzung und Review. Ein fehlender oder veralteter Beleg muss den Abschluss blockieren. Dokumentiere neue Konfigurationsfelder, Grenzen und den Rückweg im Handbuch. Veröffentliche keine lokalen Einstellungen und keine Modellprotokolle.

Use English names for files, modules, tools, configuration keys, headings and public commands. Preserve external protocol keys and localized user input.
