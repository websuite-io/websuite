# Dashboard 0.1 — die Übersicht als Modul, mit Widgets

**Status:** ✅ fertig (17. Oktober 2026). Braucht [Core 1.0.1](../../../../roadmap/v1-0-1/index.md):
System-Module, Steckplatz `home`, den Vertrag für Widgets.

| Punkt | Status |
|---|---|
| [Modul und Steckplatz](#modul-und-steckplatz) | ✅ |
| [Widget-Rahmen und Raster](#widget-rahmen-und-raster) | ✅ |
| [Bearbeiten, Seiten, Speichern](#bearbeiten-seiten-speichern) | ✅ |
| [Widgets](#widgets) | ✅ |
| [Geprüft](#geprüft) | ✅ |

## Modul und Steckplatz

✅ **Erledigt:** `modules/dashboard/` mit `kind: "system"`, im Produkt eingeschaltet. Es
belegt `home`; die Kopfzeile der Hülle mit dem App-Menü bleibt die Navigation — keine zweite
Seitenleiste. Die Karten-Übersicht bleibt im Core als Ersatz, wenn das Modul fehlt (statt sie
umzuziehen, wie zuerst geplant).

## Widget-Rahmen und Raster

✅ **Erledigt:** `WidgetShell` für alle: Kopfzeile, Zustand, „Beispieldaten“, Laden
(`Skeleton`), eigene Fehlergrenze je Widget, „nicht verfügbar“, wenn das Modul fehlt. Ein
eigenes CSS-Raster statt GridStack (entschieden): zwölf Spalten, Grössen S/M/L und frei in
Zellen, Widgets rücken nach. Keine Abhängigkeit, voll mit der Tastatur bedienbar.

## Bearbeiten, Seiten, Speichern

✅ **Erledigt:** Bearbeitungsmodus mit Ziehen, Ecke, Pfeiltasten, Menü; Katalog und Suche als
Befehlspalette (`command`); Einstellungen je Widget im Dialog, gebaut aus der Beschreibung des
Widgets; mehrere Seiten aus Vorlagen. Gespeichert je Konto (entschieden) in den
Modul-Einstellungen.

## Widgets

✅ **Erledigt:** zwölf Widgets, neun mit echten Daten — siehe [Dashboard](../../index.md#widgets).
Apps und Links sind je ein eigenes Widget mit einer Kachel, die mit der Grösse mitgeht (statt
einer Liste aller Apps in einem Widget).
Diagramme mit shadcn-svelte `chart` (entschieden), lazy geladen.

## Geprüft

Tests für die Anordnung (`layout.test.ts`), den Vertrag (`widgets.test.ts`) und die
Serverwerte (`test_api.py`). Im Browser: Hell und Dunkel, Handybreite, Ziehen und Ecke mit
der Maus, Pfeiltasten mit Fokus und Ansage, neue Seite aus Vorlage, Neuladen behält die
Anordnung.
