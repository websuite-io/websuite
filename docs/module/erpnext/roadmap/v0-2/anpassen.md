# ERPNext anpassen

**Status:** ○ geplant. Gewünscht am 20.10.2026. Teil von [ERPNext 0.2](index.md).

**Wir forken ERPNext nicht.** Jede Anpassung steckt in einer eigenen **Frappe-App**, die auf das
Standard-ERPNext installiert wird (`bench install-app`). So bleibt ERPNext updatefähig, und jede
Schicht lässt sich einzeln ein- und ausschalten. Gebaut wird in der WebSuite nur Oberfläche und
Verbindung; die Fachlogik — Belege, Steuern, Nummernkreise, Personal — rechnet ERPNext.

## Vier Schichten

| Schicht | Was | Wo | Wann installiert |
|---|---|---|---|
| **Standard** | `frappe` immer; `erpnext`, `hrms`, `crm`, `helpdesk` nur, wenn eine Erweiterung sie braucht ([Frappe](../../../frappe/index.md#wahl-über-die-erweiterungen)); Version fest (16) | offizielle Repositories | nach Wahl |
| **Grundausstattung** `modulstack_base` und `modulstack_erp` | `base`: Anmeldung, Konten, `api.info` — für jede Frappe-App; `erp`: ERPNext deutsch eingerichtet | eigene Frappe-Apps | `base` immer, `erp` mit ERPNext |
| **Branchenpakete** `modulstack_<branche>` | eigene DocTypes, Felder, Berichte, Arbeitsbereich | je Paket eine Frappe-App | bei der Installation gewählt, später nachrüstbar |
| **Je Kunde** | Felder, Formulare, Berichte eines Kunden | „Formular anpassen“ in ERPNext; nur mit Code als App `kunde_<name>` | vom Admin oder von uns |

## Grundausstattung

- **Felder** als Fixtures: Verweis auf die Organisation im CRM am *Customer*, Kennungen der
  WebSuite, wo ein Modul sie braucht.
- **Deutsch eingerichtet:** Kontenrahmen SKR03 oder SKR04, Steuervorlagen, Kleinunternehmer,
  Druckvorlagen mit eigenem Logo, aufgeräumte Arbeitsbereiche.
- **`setup.provision`:** richtet eine frische Site ohne den Assistenten von ERPNext ein (Firma,
  Kontenrahmen, Währung, Benutzer `modulstack` mit API-Schlüssel, *Social Login Key*); auf Wunsch
  mit den Demo-Daten von ERPNext.
- **`api.info`** (in `modulstack_base`): Version der Grundausstattung und die installierten Pakete — daran sieht das
  Modul, was es zeigen kann.
- **Rollen:** welche Rollen ein Konto in ERPNext bekommt, das die WebSuite für jemanden mit dem
  Recht „ERPNext öffnen“ anlegt; angemeldet wird über Libre Workspace (OIDC).

## Branchenpakete

Ein Paket bringt, was eine Branche über das Standard-ERPNext hinaus braucht, als eigene DocTypes
mit Feldern, Berichten und Arbeitsbereich. Erster Vorschlag **Werkstatt**: Fahrzeug (am Kunden),
Werkstattauftrag (Fahrzeug, Arbeiten, Teile, daraus die Rechnung), Termine. Weitere später
(Dienstleister, Handel).

In der WebSuite bekommt ein Paket seine Seiten aus Beschreibungen
([Seiten aus Beschreibungen](index.md#seiten-aus-beschreibungen)) — meist ohne eigene Svelte-Seite.
Jedes Paket wird eine eigene Version dieser Roadmap.

## Je Kunde

- **Ohne Code:** Felder und Formulare über „Formular anpassen“ in ERPNext. Das liegt in der
  Datenbank der Site und übersteht Updates.
- **Mit Code** (eigene Abläufe, Berichte, DocTypes): eine App `kunde_<name>` im selben Image oder
  in einem eigenen, nur auf der Site dieses Kunden installiert.
- Soll die WebSuite ein Kundenfeld zeigen, trägt man es in die Beschreibung der Seite ein.

## Code und Image

- **Repository** `modulstack-frappe`, getrennt von modulstack.app: die Frappe-Apps (je eine im
  eigenen Ordner, wie `bench get-app` sie braucht), der Image-Bau und die Compose-Vorlage. Es
  läuft in ERPNext, nicht in modulstack.app, und hat seinen eigenen Takt.
- **Image** `modulstack-frappe:<frappe>-<unsere>`, gebaut wie in `frappe_docker` mit
  `apps.json` (ERPNext, HRMS, Frappe CRM, Helpdesk, Grundausstattung, alle Pakete), abgelegt in der Forgejo-Registry.
  Im Image sind alle Pakete, installiert auf einer Site nur die gewählten.
- **Lizenz:** die Frappe-Apps unter GPL v3 wie ERPNext.

## Offen

- Welche Branchen nach der Werkstatt?
- Kunden-Apps: im gemeinsamen Image (einfacher) oder je Kunde ein eigenes (getrennter)?
- Frappe CRM als Anbieter für das CRM — erst mit dem Plan
  [Anbieter](../../../../roadmap/v1-3/anbieter.md); bis dahin führt das CRM der WebSuite.
