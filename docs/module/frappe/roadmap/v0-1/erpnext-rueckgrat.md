# ERPNext als Rückgrat

**Stand:** Plan vom 22. Oktober 2026. Gehört zu [Frappe 0.1](index.md); die Teile stehen in den
Roadmaps der Module, die sie bauen.

**Gewünscht (Dustin, 22.10.2026):** Projekte, Produktion, Lager, Lieferungen und Buchhaltung laufen
in **ERPNext**. Die WebSuite bildet davon das Alltägliche ab — offene Projekte, Bestände,
Lieferstatus, offene Posten — als Listen und Übersichten; der einzelne Datensatz (ein Projekt mit
Kanban, ein Fertigungsauftrag, ein Beleg) **öffnet in ERPNext**. Wer ERPNext installiert, hat das
in allen passenden Modulen.

## Entschieden (22.10.2026)

| Frage | Entscheidung |
|---|---|
| Wer führt die Daten? | **ERPNext.** Die WebSuite fragt live ab und pflegt nichts doppelt; gespiegelt wird nur, was verknüpft (Organisation im CRM ↔ Kunde in ERPNext). |
| Projekte | Mit ERPNext **führt ERPNext** die Projekte (Erweiterung `projekte.erpnext`); ohne ERPNext arbeitet das Modul wie heute mit eigenen Daten. |
| Lager, Produktion, Lieferungen | **Ein Modul „Warenwirtschaft“** mit den Seiten Bestand, Produktion, Lieferungen; Teile als Erweiterungen abschaltbar. |
| Öffnen | **Wählbar** in den Einstellungen: neuer Tab (Vorgabe) oder Fenster in der WebSuite. Fenster geht erst, wenn das Frappe-Image das Einbetten für die Adresse der WebSuite erlaubt. |

## Aufbau

```
ERPNext (Frappe)  ──►  Modul Frappe: Verbindung, ein Client, Liste aus Beschreibung, Öffnen
                         │
        ┌────────────────┼─────────────────────┬──────────────────────┐
   Buchhaltung      Projekte              Warenwirtschaft        CRM (am Kunden)
   (erpnext)        projekte.erpnext      warenwirtschaft.erpnext Beiträge: Aufträge,
   Rechnungen,      Projekte, Aufgaben,   Bestand, Fertigung,     Lieferungen, Rechnungen
   offene Posten    Fortschritt           Lieferungen
```

1. **Fundament im Modul Frappe** ([Frappe 0.1](index.md)): ERPNext im Image, eine Verbindung `frappe`
   mit Adresse für den Browser (`public_url`), **ein** Frappe-Client in `modules/frappe/public/`
   (heute drei Kopien: Buchhaltung, Frappe CRM, Helpdesk), die **Liste aus Beschreibung** (DocType,
   Spalten, Filter, live mit Blättern, Beschriftungen aus den Meta-Daten) und **Öffnen** eines
   Datensatzes (`/app/<doctype>/<name>`) als Tab oder Fenster mit „Zu … springen“.
2. **Je Aufgabe eine Erweiterung**, die eine Liste beschreibt und Plätze füllt — siehe
   [Projekte 0.5](../../../projekte/roadmap/v0-5/index.md),
   [Warenwirtschaft 0.1](../../../warenwirtschaft/roadmap/v0-1/index.md),
   [Buchhaltung 0.2](../../../erpnext/roadmap/v0-2/index.md).
3. **Anmeldung:** ERPNext meldet über Libre Workspace an (OIDC); wer „ERPNext öffnen“ darf
   (`erpnext.open`), ist beim Öffnen schon drin.

## Reihenfolge

| Schritt | Wo | Aufwand |
|---|---|---|
| ERPNext im Image, Installation über Libre Workspace, Anmeldung über Libre Workspace | Frappe 0.1, Libre Workspace 0.2 | 3–4 Tage |
| Ein Client, Verbindung `frappe` auch für die Buchhaltung, Liste aus Beschreibung, Öffnen (Tab/Fenster) | Frappe 0.1 | 3–4 Tage |
| Buchhaltung auf das Fundament, „In ERPNext öffnen“, Recht `erpnext.open` | Buchhaltung 0.2 | 2 Tage |
| Projekte aus ERPNext | Projekte 0.5 | 4–5 Tage |
| Warenwirtschaft: Bestand, Produktion, Lieferungen, am Kunden im CRM | Warenwirtschaft 0.1 | 4–5 Tage |

## Offen

- **Einbetten:** Frappe schickt `X-Frame-Options: SAMEORIGIN`. Für das Fenster muss das Image die
  Adresse der WebSuite erlauben (`frame-ancestors`), am besten über `modulstack_base` — nicht von
  Hand je Server.
- **Rechte in ERPNext:** welche Rollen ein Konto aus der WebSuite für Projekte und Lager bekommt
  (heute nur „Buchhaltung“ geplant).
- **Speicher:** ERPNext braucht ab 4 GB RAM; der Store prüft vor dem Installieren.
