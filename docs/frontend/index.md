# Frontend

SvelteKit 2 / Svelte 5 als Einzelseitenanwendung, Tailwind 4 und shadcn-svelte. Das
Frontend kennt kein Modul: App-Menü und Übersicht lesen nur, was sich bei der
Registry anmeldet. Das Gegenstück steht im [Backend](../backend/index.md), das
Gesamtbild in der [Architektur](../architektur.md).

Der Core liegt in `core/frontend/` (`design`, `shell`, `auth`, `api`, `platform`), „Skript
üben" in `modules/scripts/frontend/`. In `src/` steht nur noch die Hülle: `app.html`,
`modules.ts` und Routen, die je eine Seite aus `pages/` einbinden — siehe
[Ordnerstruktur](../ordnerstruktur.md).

| Seite | Inhalt |
|---|---|
| [Module anmelden](module.md) | Wie sich ein Modul vorne anmeldet, und warum Plugins fertig gebaut ankommen müssen |
| [Design und Einstellungen](design.md) | Tokens, drei Design-Ebenen, Entwurf gegen Gespeichert, die Reiter der Module |
| [Entwicklung](entwicklung.md) | Starten, prüfen, bauen |

Hier steht nur der Core. Was ein Modul vorne tut — beim Skript etwa Lernlogik und
Word-Import —, steht beim Modul unter [Module](../module/index.md).

## Vorne: eine Einzelseitenanwendung, mit Absicht

[`vite.config.ts`](../../vite.config.ts) stellt am Plugin `sveltekit()` auf `adapter-static` mit
`fallback: 'index.html'`, [`+layout.ts`](../../src/routes/+layout.ts) setzt
`ssr = false`. Drei Gründe fallen dort zusammen: ein zur Laufzeit nachgeladenes
Plugin kann der Server nicht vorrendern; jede Seite lädt ihre Daten ohnehin in
`onMount` hinter `requireUser()`, der SSR-Durchgang lieferte also nur einen
Ladering; und `adapter-auto` erzeugte gar kein `build/`.

Der Start läuft in dieser Reihenfolge, und die Reihenfolge ist der Punkt:

1. **`src/app.html`** — ein Inline-Skript setzt Helligkeit, Akzentfarbe und das
   gespeicherte Design, **bevor** das erste Pixel steht. Ohne das blitzt die
   Vorgabe auf. `THEME_STYLE_ID` hält das Skript und
   [`designTokens.ts`](../../core/frontend/design/designTokens.ts) zusammen,
   `designBootstrap.test.ts` prüft es.
2. **`Shell.svelte`** (eingebunden von `src/routes/+layout.svelte`) — `registerModules()` läuft im Rumpf des Instanz-Skripts,
   also vor der Vorlage. Das ist die früheste Stelle, die es im Frontend gibt, und
   damit das Gegenstück zu Djangos `ready()`. Danach: Kopfzeile mit App-Menü,
   `ConfirmDialog`, `Toaster` — und der Wächter auf `authResolved`, ohne den ein
   Neuladen einen Angemeldeten für die Dauer einer Anfrage auf die Anmeldeseite
   würfe.
3. **Die Seite** — lädt in `onMount` hinter `requireUser()`.

## Die Leitung

Alles geht über `/api`, same-origin, mit Djangos Session-Cookie und dem
`X-CSRFToken` aus dem Keks ([`csrf.ts`](../../core/frontend/api/csrf.ts)). In der Entwicklung
stellt der Vite-Proxy ([`vite.config.ts`](../../vite.config.ts)) diesen einen Ursprung
her — so verhält sich das Cookie hier wie später hinter dem Reverse Proxy: kein
CORS, kein Sonderfall.

[`restClient.ts`](../../core/frontend/api/restClient.ts) spricht einen Ausschnitt des
PostgREST-Dialekts: `.from('script_sections').select().eq('script_id', id)
.order('section_order')` wird zu `?script_id=eq.<id>&order=section_order.asc`.
Dieser Dialekt ist kein Erbstück aus Anhänglichkeit, sondern eine Rechnung: die
siebenundzwanzig Dateien, die ihn sprechen, mussten beim Umzug weg vom
Browser-Speicher nicht angefasst werden. Herausgegeben wird er über
[`core/frontend/api/db.ts`](../../core/frontend/api/db.ts) — eine Zeile, damit es genau **eine**
Datenschicht gibt und keine Weiche mehr.
