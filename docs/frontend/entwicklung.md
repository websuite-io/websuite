# Entwicklung

```bash
npm install
./dev.sh          # Django auf 8000, Vite auf 5173, Migrationen vorweg
npm run check     # Typen, Svelte und die Schichtregeln
npm test          # 23 Vitest-Dateien
npm run build     # statisches build/app/
```

[`dev.sh`](../../dev.sh) startet beides und beendet beides. Es prüft vorher die Ports
(Vite weicht sonst still aus, und man sitzt vor der falschen App), leert den
Vite-Cache nach Konfigurationsänderungen und wartet, bis Django wirklich antwortet —
sonst läuft die erste Anfrage ins Leere und man sieht einen Anmeldefehler, der keiner
ist.

## Aliase und Ordner

Der Core liegt in `core/frontend`, jedes Modul in `modules/<name>/frontend`. Importiert
wird über `#core/…` und `#modules/…` — Subpath-Imports aus `imports` in `package.json`, die
Node, Vite, Vitest und TypeScript gleich verstehen, ohne Alias in einer Konfiguration. Jeder
Import trägt seine Dateiendung (`#core/api/http.ts`, `#core/shell/PageShell.svelte`,
`#core/i18n/i18n.svelte.ts`), sonst findet TypeScript die Datei nicht. Bis SvelteKit 2 hießen sie
`$core`/`$modules` (`kit.alias`), SvelteKit 3 hat das abgekündigt; `check-layers.mjs` meldet die
alten Namen. `$lib` gibt es nicht.

Zwei Stellen, die man beim Anlegen eines neuen Ordners kennen muss:

- **`server.fs.allow` in `vite.config.ts`.** SvelteKit gibt dem Entwicklungsserver nur
  `src/` frei. Ohne den Eintrag antwortet er auf alles in `core/` und `modules/` mit 403
  und die Seite bleibt leer — Tests, Typprüfung und Build merken davon nichts.
- **`include` in `tsconfig.json`.** Die Typprüfung sieht nur, was dort steht.

## Was geprüft ist

Vorne liegt der Schwerpunkt auf dem Rechenbaren: Termine, Hinweisstufen, Bewertung,
Verkettung, Design-Tokens, Word-Import, Sicherung, Registry. Warum das Rechenbare von
dem getrennt ist, was Zustand hält, steht unter
[Rechnen gegen Halten](../architektur.md#rechnen-gegen-halten).

`npm run check` ruft am Ende `core/tools/check-layers.mjs`: der Core importiert nie aus
`modules/`, ein Modul aus einem anderen nur dessen `public/` — siehe
[Ordnerstruktur](../ordnerstruktur.md#die-regeln).

Für Tests liegt unter `core/frontend/api/testing/` ein Doppel derselben Abfragesprache
über IndexedDB. Es ist **kein** zweiter Betriebsmodus: die App läuft nur gegen den
Server. Seine Tabellen kennt es nicht von selbst: ein Modul meldet sie an
(`registerStores`), bei „Skript üben" in `modules/scripts/frontend/test/fakeDb.ts`.

!!! warning "Hinweis zur Umgebung"

    In `~/node_modules` (im Benutzerordner) liegen 181 Pakete. Node sucht beim Auflösen
    bis dorthin hinauf, wenn ein Paket im Projekt fehlt — genau daran ist der Build
    nach dem Aufräumen zuerst gescheitert. Wenn dieser Ordner nicht absichtlich da
    ist, sollte er weg.
