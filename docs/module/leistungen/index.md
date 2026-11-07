# Leistungen

**Aktuelle Version:** v0.1.0 (Beta)

**Status:** 🚧 in Arbeit (seit 25.10.2026) · **Art:** App · **Code:** `modules/leistungen/` (eigenes Repository folgt)

Was ein Kunde gekauft hat - Ware und Dienste: ein Server, eine Webseite, die monatliche Wartung,
bei einem Rechenzentrum Racks, Cages und Suites. Dazu der **Katalog der Produkte**, aus dem eine
Leistung entsteht. Bis 25.10.2026 als „Verträge und Abos“ geplant, nur für wiederkehrende Leistungen;
gewünscht von Dustin für alles, was im Kunden-Portal stehen soll.

**Der Name ist änderbar** wie jeder Modulname (Einstellungen → Module und Apps) - ein Rechenzentrum
nennt es „Flächen“ oder „Racks“.

## Was dazugehört

| Teil | Was | aus NocoDB |
|---|---|---|
| **Produkte** | Katalog: Name, Kategorie, Beschreibung, Preis netto und Zahlungsart als Vorgabe, Vorlagen-Ordner; Nummer `P{n}` nach dem [ID-Schema](../crm/roadmap/funktionsliste.md#allgemeine-verlinkungen-und-id-regeln) | „Produkte“ |
| **Leistungen** | je Organisation (und Kontakt): Bezeichnung, Produkt, Preis netto, Zahlungsart, Raten, Verkauf, Start, Ende, Kündigungsfrist, Vertragsstatus, Zahlstatus, verkauft von, Belegnummer extern, im Portal zeigen | „Sales“, „Abos“ |
| **Server** (0.2) | `S{n}`, an einer Leistung und an Projekten | „Server“ |

Drei Zahlungsarten - und was ERPNext daraus macht ([0.3](roadmap/v0-3/index.md)):

| Zahlungsart | Beispiel | in ERPNext |
|---|---|---|
| einmalig | Webseite erstellt, Server gekauft | *Sales Invoice* |
| wiederkehrend (monatlich, vierteljährlich, jährlich) | Wartung, Rack-Miete | *Subscription* |
| in Raten | Webseite in 6 Monatsraten | *Payment Schedule* an der Rechnung |

## Seiten (0.1)

| Wo | Was |
|---|---|
| `/leistungen` | alle Leistungen über alle Kunden, Filter nach Status, „Neue Leistung“ |
| `/leistungen/produkte` | der Katalog: anlegen, ändern, abschalten |
| Organisation im CRM | Beitrag „Leistungen“ (Platz `crm.organization`) mit „Neue Leistung“ |

Tabellen über die Datenbank-API: `leistungen_products`, `leistungen_services` (gemeinsam wie im CRM).
Für das Kunden-Portal: `customer_services(organization_id)` in `public/` - nur, was im Portal stehen
soll und nicht geplant ist.

## Erweiterungen, nicht im Modul

- **Projekt an einer Leistung** (`projekte`): Projekte bekommen das Produkt in die Nummer
  (`O{id}P{id}PR{id}`) - [0.4](roadmap/v0-4/index.md)
- **Webseite an einer Leistung** (`webseiten`): Aufrufe und Zustand an der Leistung und im Portal
- **Im Kunden-Portal** (`kundenportal.leistungen`): [Kunden-Portal 0.6](../kunden-portal/roadmap/index.md)
- **Branchen** bringen eigene Arten mit Feldern (`leistungen.rechenzentrum`: Höheneinheiten, Strom,
  Standort)

Roadmap: [Leistungen](roadmap/index.md).

## Seite einer Leistung

Seit 26.10.2026 hat jede Leistung eine eigene Seite `/leistungen/leistung/<id>`: Kopf mit Status,
Organisation und Produkt; Karte „Vertrag“ (Preis, Zahlungsart, Raten, Start, Ende, Kündigungsfrist,
Freigabe im Kunden-Portal); rechts Projekt und Rechnungen (Plätze `leistungen.service.project` und
`leistungen.service.invoices` im Modus `card`), Zusatzfelder und „Verweise hierher“. Die Liste und die
Organisation im CRM öffnen diese Seite; die alte Adresse `?leistung=<id>` leitet weiter.

