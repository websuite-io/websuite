# Doku

**Aktuelle Version:** v0.1.0 (Beta)

**Status:** ✅ in Betrieb · **Art:** App

Die Dokumentation — genau diese Website — als App in WebSuite: im App-Menü wie jede andere,
die fertige Website (`mkdocs build`) **unverändert in einem iFrame** auf der ganzen Fläche unter
der Kopfzeile. Keine Nachbildung der Navigation in Svelte: was MkDocs baut, ist, was man sieht.

- **Adresse:** `/doku`; `/doku?seite=module/crm/` öffnet eine bestimmte Seite (für Verweise aus
  den Apps).
- **Oben rechts:** zur Startseite der Doku, in neuem Tab öffnen (die Seite, auf der man gerade ist).
- **Nur für Angemeldete:** ausgeliefert vom Core unter `/docs/`
  (`core/backend/platform/docs_view.py`), unangemeldet geht es zur Anmeldung. Einbetten darf
  sie nur die eigene App (`X-Frame-Options: SAMEORIGIN`).
- **Gebaut** wird sie mit `npm run docs:build` nach `build/docs` (`MODULSTACK_DOCS_DIR`
  überschreibt den Ort). Fehlt der Bau, meldet
  `/docs/` das.

Das Modul hat kein eigenes Backend außer dem Eintrag (`backend/apps.py`), keine Tabellen.

Was geplant ist: [Roadmap](roadmap/index.md).
