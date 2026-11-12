# Roadmap: CRM

**Aktuelle Version:** v0.9.0 (Beta)

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in der [Roadmap von modulstack.app](../../../roadmap/index.md).
Alle Punkte stammen aus der [Funktionsliste](funktionsliste.md) — 27 Punkte nach Aufwand.

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| [1.0](v1-0/index.md) | Saubere Daten, nichts vergessen: Dubletten, Import und Wiedervorlagen seit 0.8; es fehlen Mail-Verlauf, Sichtbarkeit je Gruppe, Verlauf und Papierkorb, [Onboarding](../../../roadmap/v1-3-8/onboarding.md) (Organisation, Kontakt, Wiedervorlage ✅ 7.11.2026; Mail verknüpfen offen) — [Weg zu 1.0](../../weg-zu-1-0.md) | 1.3.8 + Mail 0.1 | ○ geplant |
| [0.9](v0-9/index.md) | Lead-Modell entfernen: Kampagnen, Umami, NocoDB, Frappe, Kennzahlen zeigen nur noch auf die Organisation ([Eine Liste statt Leads](v0-7/organisationen.md)) | 1.3.8 | 🚧 Beta |
| [0.8](v0-8/index.md) | Saubere Daten, aus 1.0 vorgezogen: Dubletten finden und zusammenführen, Import aus Excel/CSV/vCard und Export, Wiedervorlagen, breitere Massenänderung, Suche oben, ohne Skript-Modul | 1.3.8 | ✅ fertig |
| [0.7](v0-7/index.md) | Terminbuchung (Cal.com oder Nextcloud-Termine) und Telefonie als Erweiterungen; [Gespräche](v0-7/gespraeche.md) mit Notizen, Vorlagen, Transkripten und Aufnahmen ✅ | 1.3 | ○ geplant |
| [0.6](v0-6/index.md) | Frappe CRM: Organisationen, Kontakte und Leads dorthin, Status aus der Pipeline zurück; `public/` für Erweiterungen, die das CRM spiegeln | 1.3 | 🚧 in Arbeit (Beta) |
| [0.5](v0-5/index.md) | Für die [Kampagnen](../../kampagnen/index.md): Leads aus Formularen (`public/`), Platz `crm.lead` auf der Lead-Seite | 1.3 | ✅ fertig |
| 0.4.1 | Demo-Daten für die [Testversion](../../testversion/index.md): `crm_demo` als Funktion, angemeldet mit `register_demo_data`; `demo_organization_ids()` in `public/` | 1.3 (Testversion) | ○ geplant |
| [0.4](v0-4/index.md) | Anruftypen (Einstellungen, je Typ ein Skript), Ablauf Typ → erreicht → Skript → nächster Lead, Status aus dem Skript, Formulare nach NocoDB | 1.3 · Skript 0.11 | ✅ fertig |
| [0.3](v0-3/index.md) | Abgleich mit NocoDB: holen, planmässig abgleichen, zurückschreiben | 0.8 | ✅ fertig |
| [0.2](v0-2/index.md) | Englisch: alle Texte über `t()`, Begriffe nach der SalesSuite | 1.3 (Zwei Sprachen) | ✅ fertig |
| 0.1.2 | Lizenzdateien im Paket (`LICENSE`, `COPYRIGHT.md`, `ADDITIONAL-TERMS.md`) für das eigene Repository | 1.0 | ✅ fertig |
| [0.1.1](v0-1-1/index.md) | Als Paket installierbar | 1.0 | ✅ fertig |
| [0.1](v0-1/index.md) | CRM lokal, ohne NocoDB: Organisationen, Kontakte, Leads, Chronik, Anrufansicht, Lead-Liste am Handy | 0.7 + die CRM-Punkte aus 0.8 | ✅ fertig |

✅ fertig · 🚧 in Arbeit · ○ geplant

!!! note "Abweichung gegen die Funktionsliste"

    In der [Funktionsliste](funktionsliste.md#vorgeschlagene-reihenfolge) steht NocoDB vor der
    Anrufansicht. Umgedreht — die Anrufansicht beantwortet die Frage, die das Vorhaben
    kippen kann („taugt das beim echten Telefonieren?"), NocoDB beantwortet keine.
    Ebenso empfiehlt der [Plugin-Plan](../../../roadmap/v1-0/plugins.md#verhältnis-zum-crm-plan),
    das CRM erst nach Teil B als erstes Plugin zu bauen; auch das ist umgedreht: die Registry
    trägt ein zweites Modul schon heute.

## Was davon im Core gebaut wird

Einige der 27 Punkte sind keine CRM-Arbeit, sondern Core — sie stehen deshalb in der
Roadmap von modulstack.app:

| Punkt | Wo |
|---|---|
| [6 Ausgehender HTTP-Client](funktionsliste.md#6-ausgehender-http-client-im-backend) | [Core 0.8](../../../roadmap/v0-8/index.md#ausgehender-http-client) |
| [8 Produktionseinstellungen](funktionsliste.md#8-produktionseinstellungen) | [Core 1.1, Betrieb](../../../roadmap/v1-1/betrieb.md) |
| [10 Filteroperatoren und Blättern](funktionsliste.md#10-filteroperatoren-und-blättern-in-der-api) | [Core 0.8](../../../roadmap/v0-8/index.md#filter-und-blättern-in-apidb) |
| [22 Handy-Besonderheiten](funktionsliste.md#22-handy-besonderheiten) | Safe Area, `touch-action`: [Core 0.8](../../../roadmap/v0-8/index.md#der-rahmen-fürs-handy); `facingMode`, Wake Lock, Vollbild: [Skript 0.9](../../skript/roadmap/v0-9/index.md) |
| [23 Installierbar machen (PWA)](funktionsliste.md#23-installierbar-machen-pwa) | [Core 0.8](../../../roadmap/v0-8/index.md#installierbar-machen-pwa) |
| [24 SQLite → PostgreSQL](funktionsliste.md#24-sqlite--postgresql) | [Core 1.1, Betrieb](../../../roadmap/v1-1/betrieb.md) |
| [25 Betrieb: Server, Domain, HTTPS](funktionsliste.md#25-betrieb-server-domain-https) | [Core 1.1, Betrieb](../../../roadmap/v1-1/betrieb.md) |

## Entschieden (12. Oktober 2026, mit 0.1)

| Frage | Entscheidung |
|---|---|
| Telefoniert mehr als eine Person, werden Leads zugeteilt? | **Ja, gemeinsame Daten.** Jedes angemeldete Konto sieht und bearbeitet alles; Leads haben „zugeteilt an“. Skripte bleiben pro Konto. |
| Ist das ID-Schema verbindlich? | **Ja, als zweite Kennung** (`display_id`) neben der UUID. Im CRM gebaut für Organisation, Kontakt (Mitarbeiter) und Aktivität (Kontakthistorie); Projekte, Tickets und Produkte tragen es in ihren Modulen - Stand in der [Funktionsliste](funktionsliste.md#allgemeine-verlinkungen-und-id-regeln). |
| Was ist das Ergebnis eines Anrufs? | Die Liste ist der **Status des Leads** (11 Werte). Ein Anruf hält erreicht, Termin, Dauer, Notiz und den neuen Status fest. |
| Tabellenpräfix | `crm_` |
| `external_id`, `updated_at`, `synced_at` | von Anfang an, an jeder Tabelle |

## Entscheidungen, die noch fallen müssen

- **Gespeicherte Filter und ODER-Filtergruppen** in der Lead-Liste (SalesSuite-Vorbild) —
  nicht in 0.1. Brauchen ein Speichermodell (pro Konto oder gemeinsam?) und ODER im Dialekt
  von `/api/db`.

Weitere offene Fragen stehen in der Funktionsliste unter
[Offene Entscheidungen](funktionsliste.md#offene-entscheidungen).

## Englisch

Gewünscht am 18. Oktober 2026: Der Core ist seit 1.3 auf Deutsch und Englisch
([zwei Sprachen](../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)), dieses Modul noch nicht. Kommt mit der nächsten Version des
Moduls. Die Texte kommen in `frontend/messages.ts` und mit `messages` in `register()`. Das Datum in `lib/chronicle.ts` folgt dann `language.locale` statt fest `de-DE`. Wie es geht: [Sprachen](../../../frontend/sprachen.md).

✅ Erledigt mit [0.2](v0-2/index.md).
