# CRM 0.2 — Englisch

**Status:** ✅ fertig. Braucht [Core 1.3](../../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)
(`t()`, `messages` in `register()`).

Gewünscht am 18. Oktober 2026: das CRM auf Deutsch und Englisch, wie der Core. Das CRM ist an
der [SalesSuite](../funktionsliste.md#salessuite-als-ux--und-funktionsvorbild) ausgerichtet,
deshalb folgen die englischen Begriffe dem Vertriebsvokabular dort: Lead, Organization,
Contact, Activity, Call, Appointment.

| Punkt | Status |
|---|---|
| Alle Texte des CRM in `frontend/messages.ts`, Deutsch und Englisch, angemeldet mit `messages` in `register()` | ✅ |
| Die 11 Status der Leads mit englischer Bezeichnung; gespeichert wird weiter derselbe Wert | ✅ |
| Datum und Uhrzeit in der Chronik nach `language.locale` statt fest `de-DE` | ✅ |
| Beschreibung, Unterseiten, Widget und Namen in der Sicherung als Textschlüssel. Der Core zeigt diese Felder über `t()` (siehe [Sprachen](../../../../frontend/sprachen.md#texte-eines-moduls)) | ✅ |

✅ **Erledigt** (18. Oktober 2026):

- **Texte:** 200 Texte in [`frontend/messages.ts`](../../../../../modules/crm/frontend/messages.ts).
- **Gespeicherte Texte in der Chronik:** „Lead angelegt", „Notiz" und ähnliche schreiben
  Server und Erfassung auf Deutsch in `summary`. Die Chronik zeigt sie in der Sprache der
  Oberfläche (`STORED_SUMMARIES` in `lib/chronicle.ts`). Gespeichert wird weiter Deutsch.
- **Begriffe:**

  | Deutsch | Englisch |
  |---|---|
  | Organisation, Kontakt, Lead | Organization, Contact, Lead |
  | Chronik | Timeline |
  | Anrufansicht, Gesprächsleitfaden | Call view, Call guide |
  | Handy-Liste | Mobile list |
  | Ergebnis, Termin vereinbart | Outcome, Appointment set |

- **Die 11 Status:** Lead, Qualification call, Qualification call follow-up, Closing call,
  Closing call follow-up, Customer, Unqualified, Churned, Duplicate, Invalid,
  Supplier/Business partner.
- **Die Felder der Anmeldung** werden jetzt auch im Dashboard, in der Sicherung und im Store
  über `t()` gezeigt.

**Bleibt deutsch:** Meldungen des Servers, wie im ganzen Core
([zwei Sprachen](../../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)), und was
Benutzer selbst eingeben (Skripte, Notizen, Art der Organisation).
