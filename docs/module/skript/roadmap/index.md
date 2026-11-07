# Roadmap: Skript

**Aktuelle Version:** v0.13.0 (Beta) — steht in
[`modules/scripts/module.json`](../../../../modules/scripts/module.json) und wird beim
Abschluss einer Version hier eingetragen. 0.11 kam vor 0.9 und 0.10; 0.9 ist mit `scripts.video` in 0.13 aufgegangen.

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in der [Roadmap von modulstack.app](../../../roadmap/index.md).

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| [1.0](v1-0/index.md) | Fürs Team: Skripte teilen, Lernstand des Teams, Vorlagen, Suche; Whisper, Word und Video als Erweiterungen — [Weg zu 1.0](../../weg-zu-1-0.md) | 1.3.8 | 🚧 in Arbeit |
| [0.13](v0-13/index.md) | Zweiter Teil von 1.0: Teleprompter und Aufnahme (`scripts.video`), KI-Coach (`scripts.coach`), Barrierefreiheit mit axe und Tastatur, Demo mit Team, geteilte Karte | 1.3.8 | ✅ fertig (Beta) |
| [0.12](v0-12/index.md) | Erster Teil von 1.0: teilen, Lernstand des Teams, Vorlagen, Suche und Archiv, Erinnerung, Aufnahmen aufräumen; Whisper und Word als Erweiterungen; Englisch vollständig | 1.3.8 | ✅ fertig (Beta) |
| 0.11.1 | Demo-Daten für die [Testversion](../../testversion/index.md): `create_demo_phone_script` mit `register_demo_data` anmelden | 1.3 (Testversion) | ✅ mit Core 1.3.7, ergänzt in 0.13 |
| [0.11](v0-11/index.md) | Bedeutung an Antworten (Termin, Status) für das CRM | 1.3 | ✅ fertig |
| [0.10](v0-10/index.md) | Historie: wann geübt, mit welchem Erfolg, mit welcher Fassung | 0.7 | ○ geplant |
| [0.9](v0-9/index.md) | Video als eigener Modus, Teleprompter am Handy | 0.8 (Handy-Rahmen); am Handy prüfbar mit 1.1 (Server, HTTPS) | ◐ als `scripts.video` in [0.13](v0-13/index.md); am Handy offen |
| 0.8.2 | Lizenzdateien im Paket (`LICENSE`, `COPYRIGHT.md`, `ADDITIONAL-TERMS.md`) für das eigene Repository | 1.0 | ✅ fertig |
| [0.8.1](v0-8-1/index.md) | Als Paket installierbar: Routen im Modul, npm-Pakete in `module.json` | 1.0 | ✅ fertig |
| [0.8](v0-8/index.md) | Gespräch üben: das System spielt den Kunden und gibt die Varianten vor | 0.7 | ✅ fertig |
| [0.7](v0-7/index.md) | Fassung am Versuch, Durchgangszähler, Spracherkennung mit Hinweis, Dateien mit ihren Zeilen löschen | 0.7 | ✅ fertig |

✅ fertig · 🚧 in Arbeit · ○ geplant

Vor 0.7 hatte das Modul keine eigene Roadmap; was es bis dahin betraf, steht in den
Core-Versionen [0.6](../../../roadmap/v0-6/index.md) und
[0.7](../../../roadmap/v0-7/index.md).

## Entscheidungen, die noch fallen müssen

**Aus dem Historie-Plan, blockiert nur dessen Schritte 6 und 8 (0.10):**

- Was heißt „wann benutze ich welche Version" — geübt, oder im Gespräch verwendet?
- Was meint „Aufnahmen Speicher" — Übersicht, oder Aufräumregeln?

**Aus der Sicherheit:** Die Netzstimme beim Vorlesen eines Einwands — so lassen, oder das
Vorlesen in Browsern ohne lokale deutsche Stimme abschalten? Siehe
[Posten 1](../../../roadmap/v0-7/sicherheit.md#1--die-spracherkennung-sagt-nicht-wohin-sie-spricht).

Weitere offene Fragen stehen im Plan selbst:
[Historie](v0-10/historie.md#was-ich-für-diesen-plan-nicht-entscheiden-konnte).

## Englisch

Gewünscht am 18. Oktober 2026. ✅ **Erledigt** mit [0.12](v0-12/index.md): alle Texte der
Oberfläche stehen in `frontend/messages.ts` (Deutsch und Englisch), die Erweiterungen bringen ihre
eigenen mit; `npm run check` prüft beides ([Core 1.3.8](../../../roadmap/v1-3-8/index.md#sprachen-vollständig-prüfen)).
