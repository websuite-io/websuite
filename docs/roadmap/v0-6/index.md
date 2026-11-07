# Version 0.6

**Status:** ✅ fertig mit 0.6.9.

Aus einer Anwendung wurde eine Plattform mit einem Modul — ohne neues Verhalten.

| Punkt | Status |
|---|---|
| [Die Plattform-Naht ziehen (Plugin-Plan, Teil A)](#die-plattform-naht-ziehen) | ✅ |
| [Einstellungen neu bauen, Anmeldeseite reparieren](#einstellungen-neu-bauen) | ✅ |
| [Ballast entfernen](#ballast-entfernen) | ✅ |

## Die Plattform-Naht ziehen

✅ **Erledigt:** Schritte 1–9 des [Plugin-Plans](../v1-0/plugins.md#teil-a--die-naht-ziehen-kein-neues-verhalten)
— `core`-App, Registry, API-Umzug, `Table` statt `isinstance(row, Recording)`, Sicherung je
Modul, `UserSettings` aufgespalten, `types.ts` geteilt, Seitenleiste und SPA, Routen
umgedreht. Wie es heute aussieht, steht unter [Registry und Modulgrenze](../../backend/registry.md).

!!! warning "Zwei Haken waren gesetzt, aber nicht eingelöst"

    Schritt 2 versprach „`owned_via` endlich benutzen", Schritt 6 „`settingsDraft.ts` füllt
    seine Reiter aus Modulbeiträgen". Schritt 6 ist seit
    [0.7](../v0-7/index.md#ordnerstruktur-nach-dem-white-paper) eingelöst, Schritt 2 ist offen —
    siehe [Bekannte Fehler](../bekannte-fehler.md#ein-haken-im-plugin-plan-ist-nicht-eingelöst).

Teil B (Schritte 10–14) ist nach [1.0](../v1-0/index.md) verschoben.

## Einstellungen neu bauen

✅ **Erledigt:** alle zwölf Schritte. Der Plan ist eine eigene Seite:
[Einstellungen neu bauen, Anmeldeseite reparieren](einstellungen.md). Er bleibt stehen, weil
er das Entwurf-gegen-Gespeichert-Modell und die drei Design-Ebenen begründet, und darauf
bezieht sich Code bis heute.

## Ballast entfernen

✅ **Erledigt:**

- [x] alte Vorlagendateien
- [x] Supabase: Ordner `supabase/` (15 SQL-Migrationen, 2 Edge Functions) und
      die Pakete `@supabase/ssr`, `@supabase/supabase-js`
- [x] Vite-Template-Reste: `index.html` im Wurzelverzeichnis (zeigte auf ein
      `src/main.ts`, das es nicht gibt), `tsconfig.node.json`, `src/assets/`
- [x] Unbenutzte Pakete: `clsx`, `tailwind-merge`, `class-variance-authority`
- [x] Der Browser-Modus: `src/lib/local/`, die Weiche in `supabaseClient.ts`
      (heisst jetzt `core/frontend/api/db.ts`), `PUBLIC_TEXTFLOW_BACKEND`, `.env`

Nicht entfernt, obwohl es danach aussah — jeweils mit Grund:

| Behalten | Warum |
|---|---|
| `@huggingface/transformers`, `@xmldom/xmldom` | werden **dynamisch** importiert (`await import(…)`) und tauchen in keiner `from`-Suche auf |
| `@internationalized/date` | `peerDependency` von bits-ui |
| `static/vite.svg` | ist das Favicon in `app.html` |
| `core/frontend/api/testing/` | der frühere lokale Client, jetzt ausdrücklich ein **Test-Doppel**. Kein zweiter Betriebsmodus — aber das Einzige, wogegen sich der Versionsimport vollständig prüfen lässt |

Neu dazugekommen: `cookie` als `devDependency`. Der gebaute Server importiert
sie beim Prerender; vorher lag sie nur zufällig durch `@supabase/ssr` an der
richtigen Stelle.

Aus derselben Notiz stammt der Wunsch nach einer Historie („Wann hab ich gelernt und mit
welchem Erfolg", „Wann benutze ich welche Version", „Aufnahmen Speicher") — er ist als
[Historie](../../module/skript/roadmap/v0-10/historie.md) nach Skript 0.10 gewandert, sein erster Schritt nach
[Skript 0.7](../../module/skript/roadmap/v0-7/index.md#script_version-an-den-übungsversuchen).
