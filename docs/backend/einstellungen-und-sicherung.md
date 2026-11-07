# Einstellungen und Sicherung

## Einstellungen

Wie die Einstellungsseite Entwurf und Gespeichert gegeneinander hält, steht unter
[Design und Einstellungen](../frontend/design.md).

Modulwerte liegen in `core.ModuleSettings`, eine Zeile je Modul und Benutzer, nicht
in einem gemeinsamen JSON-Feld: aus einem gemeinsamen Blob löscht jeder, der beim
Schreiben etwas vergisst, still die Einträge der anderen.
[`/api/settings`](../../core/backend/platform/settings_api.py) prüft die Werte eines
Moduls nicht — es kann sie nicht kennen; die Normalisierung macht das Modul im Frontend.

## Sicherung

[`core/backend/platform/backup.py`](../../core/backend/platform/backup.py) hält den Rahmen — Format, Reihenfolge,
Transaktion, Aufräumen — und weiss nicht, was darin steht; jedes Modul liefert seinen
Beitrag. Export und Import laufen unter `/settings` im Reiter **Daten**, als ZIP
(`backup.json` plus Aufnahmen) oder als JSON mit den Metadaten. Dieselbe Datei liest
`manage.py import_backup` von der Kommandozeile. Ältere Sicherungen bleiben lesbar,
auch die, die noch `textflow-backup` im Kopf stehen haben.

## Konto

Export, Import und Grössenschätzung stehen unter `/api/account`
([`platform/account.py`](../../core/backend/platform/account.py)), der Passwortwechsel unter
`/api/auth/password` ([`accounts/auth_api.py`](../../core/backend/accounts/auth_api.py)).
Beides lag bis zum Umbau nach dem White Paper im Modul `scripts`, weil die Schätzung dessen
Modelle zählte. Jetzt liefert jedes Modul in seinem Sicherungsbeitrag `file_stats(user)` —
Anzahl und Grösse seiner Dateien, aus der Datenbank gezählt —, und der Core summiert. Eine
Installation ohne „Skript üben" hat damit weiter Sicherung und Passwortwechsel.

| Ein Sicherungsbeitrag liefert | Pflicht |
|---|---|
| `module`, `order` | ja |
| `tables()` — die Registry-Namen, die in die Datei sollen | ja |
| `files(user)` — `(pfad, FieldFile)` je Datei | ja |
| `clear(user)` — nur für „Alles ersetzen" | ja |
| `restore(user, data, open_file, written_paths)` | ja |
| `file_stats(user)` — `(anzahl, bytes)` für die Schätzung | nein, sonst `(0, 0)` |
