# Version 1.3.2.1 — Sicherheitsupdate zu 1.3.2

**Status:** ✅ Release v1.3.2.1 (12.11.2026). Das erste Sicherheitsupdate mit vierter Stelle
([Wartungslinien](../v1-3-13/wartung.md), Stufe 1). Gleicher Funktionsumfang wie [1.3.2](../v1-3-2/index.md).

## Neu in dieser Version

- **Behoben:** **Sicherheitsupdates im Docker-Image:** Das Image bringt jetzt die Sicherheitsupdates von Debian mit, auch wenn das Basis-Image sie noch nicht hat – darunter eine Korrektur der Komprimierung (zlib), die sich sonst zum Ausführen fremden Codes nutzen ließe.
- **Neu:** **Sicherheitsupdates für ältere Versionen:** Versionsnummern können eine vierte Stelle haben (1.3.2.1). Updates mit vierter Stelle schließen nur Lücken und ändern sonst nichts.

### Backend

- **Neu:** **Vierte Stelle überall:** Update-Dienst (Python und Rust), `update.sh`, `requires_core` und das Release-Werkzeug verstehen `vX.Y.Z.P`; `v1.3.2` zählt wie `v1.3.2.0`, `v1.3.2.1` ist neuer als `v1.3.2` und älter als `v1.3.3`. `package.json` bleibt dreistellig (npm erlaubt nichts anderes).
- **Behoben:** **Image bricht laut ab:** `apt-get` im Image lädt über https, versucht es fünfmal und bricht ab, wenn die Paketlisten nicht laden – vorher blieb ein Paket still auf altem Stand.
- **Neu:** **Image nachholen:** `npm run release -- image --push` baut das Business-Image einer fertigen Version neu, mit dem Rezept des aktuellen Stands.
- **Behoben:** **Fehlalarm von gitleaks:** Spaltennamen im CRM-Import gelten als geprüft, für jeden Schnappschuss eines Release – vorher brach `business` ab.

Server mit v1.3.2 erkennen v1.3.2.1 noch nicht von selbst (ihr Update-Dienst kannte nur drei Stellen) – einmal von
Hand aktualisieren: `sudo modulstack-update --channel`, bei Docker das Image `:latest` neu ziehen.
