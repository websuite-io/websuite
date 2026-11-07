# Webseiten 1.1: Astro-Seiten (`webseiten.astro`)

**Status:** ○ geplant. Gewünscht am 30.10.2026. **Braucht Core:** 1.3.8 (Verbindungen, Upload-Grenzen,
Verlauf). **Entschieden am 30.10.2026:** bearbeitet wird nur **Markdown**, kein MDX. Kein headless
WordPress und kein Shop in Astro: ein Online-Shop ist ein normales WordPress (WooCommerce), das dieses
Modul wie jede WordPress-Seite betreut; auch kein ERPNext-Webshop.

Neben den WordPress-Seiten auch Seiten mit [Astro](https://astro.build/) betreuen und ihre Inhalte in
der WebSuite bearbeiten. Eine Erweiterung des Moduls, geschaltet unter Webseiten → Einstellungen.

## Wie es arbeitet

- Eine Astro-Seite ist ein **Git-Repository**: Inhalte als Markdown mit Frontmatter unter
  `src/content/`, Bilder unter `public/`. Die WebSuite liest und schreibt diese Dateien über die API
  des Git-Servers (Forgejo, GitHub, GitLab) — kein git auf dem Server, keine Datenbank, kein
  laufender Astro-Prozess.
- **Speichern ist ein Commit** — direkt auf den Hauptzweig oder, für eine Freigabe, auf einen eigenen
  Zweig mit Merge-Anfrage.
- **Formulare fürs Frontmatter** (Titel, Datum, Autor, Bild …) aus den JSON-Schemas, die
  `astro sync` unter `.astro/collections/` erzeugt; ohne Schema ein freies Formular aus den
  vorhandenen Feldern.
- **Gebaut wird in der CI des Repositorys** (Forgejo Actions o. ä.), nicht in der WebSuite: ein
  Commit baut und veröffentlicht die Seite, die WebSuite zeigt den Stand des Builds.
- **Nur Markdown:** `.mdx` erscheint nur lesend mit Hinweis — MDX kann Komponenten, also Code,
  enthalten.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Verbindung „Git-Repository“ (Adresse, Zweig, Token; Ändern mit frischer Anmeldung), Seite der Art Astro in der Übersicht neben WordPress | 1 Tag | ○ |
| Dateibaum der Inhalte, Editor für Markdown mit Vorschau des Texts, Formular fürs Frontmatter, Bilder hochladen nach `public/` (Grenze, Typ am Inhalt) | 2 Tage | ○ |
| Speichern als Commit, wahlweise Zweig + Merge-Anfrage zur Freigabe; Verlauf der Änderungen | 1 Tag | ○ |
| Formulare aus den Schemas von `astro sync`, neue Einträge je Collection, mehrsprachige Inhalte | 2–3 Tage | ○ |
| Stand des Builds (Actions des Git-Servers), Link zur Vorschau je Zweig, falls die CI eine baut | 1–2 Tage | ○ |
| Rechte je Gruppe (wer bearbeitet, wer freigibt), Unternehmen, „aus heißt aus“-Test, Sicherheitsvertrag | 1 Tag | ○ |

## Sicherheit

- Der Token gehört zur Verbindung, wird nie angezeigt, und erlaubt nur dieses Repository.
- Pfade nur unter `src/content/` und `public/`, keine Dateien außerhalb, keine Konfiguration
  (`astro.config.*`, `package.json`, Workflows) — sonst wäre es Code bearbeiten.
- Markdown wird in der Vorschau ohne rohes HTML gezeigt, Links mit `safeHref`.
- Bearbeiten ist ein Weg „Daten nach außen“: nur mit Sitzung, nicht mit API-Schlüssel.
