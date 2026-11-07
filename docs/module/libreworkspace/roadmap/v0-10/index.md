# Libre Workspace 0.10 — Geräte, WordPress, Add-ons

**Status:** ○ geplant (20.10.2026). Braucht Core 1.3. Herkunft:
[Abgleich mit dem Portal](../abgleich.md#geräte-und-wordpress).

## Punkte

| Punkt | Status |
|---|---|
| **Geräte (m23):** Rechner im Netz – Liste, hinzufügen, löschen, Gruppen, Skript ausführen, Neustart, Herunterfahren, SSH-Schlüssel, Pakete suchen, installieren, entfernen. Vielleicht ein eigenes Modul „Geräte“ – entscheiden | ○ |
| **WordPress-Instanzen** von Libre Workspace: anlegen, ändern, löschen, optimieren – zusammen mit dem Modul [Webseiten](../../../webseiten/index.md), das WordPress-Seiten schon überwacht | ○ |
| **Eigene Add-ons** hochladen und entfernen (`/unix/addons`); Add-on-Ersteller | ○ |

## Offen

- Geräte als eigenes Modul oder unter Server? Vorschlag: eigenes Modul, weil es Rechner der
  Mitarbeiter betrifft, nicht den Server.

## Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Status |
|---|---|
| Geräte (m23) als Erweiterung `libreworkspace.m23` - fremdes System, nicht jeder hat es | ○ |
| **`libreworkspace.umstieg`**: Footer aus der alten WebSuite übernehmen (`FooterImport`) - braucht einen Platz für Bereiche der Verwaltung | ○ |
| Sicherungen bleiben im Modul (Grundfunktion von Libre Workspace) | — |
