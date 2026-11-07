# Libre Workspace 0.8 — Daten

**Status:** ○ geplant (20.10.2026). Braucht Core 1.3. Herkunft:
[Abgleich mit dem Portal](../abgleich.md#daten-unixdata_management-unixfile_explorer).

Unter **Server → Verwaltung → Systemverwaltung**: Platten, Datenexport und -import,
Dateiexplorer – heute „Dateiimport/-export“ und „Dateiexplorer“ als Links ins Portal.

## Punkte

| Punkt | Status |
|---|---|
| **Platten und Partitionen:** Liste mit Größe und Belegung, einhängen, aushängen (`mount`, `umount`) | ○ |
| **[Speicherorte und Dienste verschieben](speicherorte.md):** Speicherorte (SSD, Storage Box) verwalten, einen Dienst per Knopf von A nach B verschieben – Zielauswahl, Fortschritt, Rückgängig | ○ |
| **Datenexport:** Ziel wählen, starten, Fortschritt, abbrechen (`data_export`, `abort_current_data_export`) | ○ |
| **Datenimport:** Quelle wählen, prüfen, übernehmen (`data_import_1/2`, `pick_folder`) | ○ |
| **Dateiexplorer:** Ordner des Servers ansehen und herunterladen – mit den Regeln der [Sicherungen](../v0-4/sicherungen.md): nur Administratoren, erneut anmelden, Protokoll, keine Verweise nach außen | ○ |

**Fertig, wenn** „Dateiimport/-export“ und „Dateiexplorer“ in der Seitenleiste nicht mehr ins
Portal führen.

## Voll-Sicherung

Gewünscht am 22.10.2026, Teil der [Voll-Sicherung im Core](../../../../roadmap/v1-3-2/voll-sicherung.md):
Libre Workspace kommt mit in die eine Datei — wählbar nur die Einstellungen oder auch alle Daten.

| Punkt | Status |
|---|---|
| **Einstellungen exportieren:** Konfiguration, installierte Apps und ihre Einstellungen, Benutzer und Gruppen — als Teil des Stroms, über die Erweiterung (root) | ○ |
| **Daten exportieren (wählbar):** aus der letzten Borg-Sicherung (`borg export-tar`) oder direkt aus den Ordnern; Größe vorher schätzen | ○ |
| **Einspielen:** auf einem Server, auf dem Libre Workspace läuft — Einstellungen, Apps neu installieren, Daten zurück, Nextcloud `occ files:scan`; nur über die Erweiterung, nur mit dem Auftrag aus der WebSuite | ○ |
