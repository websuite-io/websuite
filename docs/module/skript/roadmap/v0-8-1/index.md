# Skript 0.8.1 — als Paket installierbar

**Status:** ✅ fertig (17. Oktober 2026). Braucht Core 1.0.

Fachlich ändert sich nichts. „Skript üben“ lässt sich seit dieser Fassung als Paket packen,
deinstallieren und wieder installieren — siehe [Module verwalten](../../../../backend/module-verwalten.md)
und [Core 1.0](../../../../roadmap/v1-0/index.md#skript-üben-als-paket).

| Punkt | Aufwand | Status |
|---|---|---|
| [Routen im Modul](#routen-im-modul) | Minuten | ✅ |
| [npm-Pakete in `module.json`](#npm-pakete-in-modulejson) | Minuten | ✅ |
| [Probe: deinstallieren und aus dem Paket installieren](#probe-deinstallieren-und-aus-dem-paket-installieren) | Stunden | ✅ |

## Routen im Modul

✅ **Erledigt:** Die 13 Routendateien zogen von `src/routes/scripts/` nach
`modules/scripts/routes/`, samt der Umleitung `read-along` → `audio-practice`. Gespiegelt
werden sie vom Core ([Routen der Module](../../../../backend/module-verwalten.md#routen-der-module)).

## npm-Pakete in `module.json`

✅ **Erledigt:** `npm_dependencies` nennt, was das Modul importiert — `@dagrejs/dagre`,
`@huggingface/transformers`, `@xmldom/xmldom`, `@xyflow/svelte`, `jszip`, `lucide-svelte`,
`svelte-sonner`, für die Tests `fake-indexeddb`. Der Installer prüft daran, ob der Core sie
hat; `npm run check` meldet jeden Import, der in der Liste fehlt.

## Probe: deinstallieren und aus dem Paket installieren

✅ **Erledigt** gegen eine Kopie der Datenbank: `npm run pack -- scripts` (154 Dateien),
CRM und Skript deinstalliert, Tabellen behalten, dann beide aus ihren Paketen installiert.
Die Dateien waren danach identisch mit vorher, alle Skripte wieder da.
