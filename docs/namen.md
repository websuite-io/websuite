# Namen: WebSuite und modulstack.app

**Entschieden am 23.10.2026.** Eine Regel, die der Code schon vorgibt:

> **Was in** `core/` **liegt, ist modulstack.app. Was in** `modules/` **und** `products/` **liegt, ist WebSuite.**

Der Core kennt kein Modul (`check-layers.mjs`), also ist die Grenze der Namen dieselbe wie die
Grenze im Code — wie bei Frappe (Framework) und ERPNext (Produkt).

|                  | modulstack.app — der Core (nur „modulstack.app“, nicht „modulstack.app Core“)                                                                                                                                      | WebSuite — das Produkt                                                                                                                       |
|------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------|
| Was              | der Baukasten: Anmeldung, Rechte, Gruppen, Fenster, Kopfzeile, Store, Installer, Updates, Sicherung, Verbindungen, Webhooks, Ereignisse, Doku-App                                                                  | was darauf aufbaut: CRM, Tickets, Kampagnen, Projekte, Skript …, die Anbindung an Libre Workspace, Name, Logo, Farbe, die Auswahl der Module |
| Wo im Code       | `core/`, `src/`, `core/deploy/`                                                                                                                                                                                    | `modules/`, `products/websuite/`, `get.sh`                                                                                                   |
| Wer es sieht     | Entwickler — in der App nur unter Einstellungen → Über → *Technische Details* („Core: modulstack.app 1.3.1“) und unter Rechtliches (Lizenz, Urhebervermerk); der Fuß jeder Seite nennt nur WebSuite und die Lizenz | Kunden — App, Store, Installation, Releases, Website                                                                                         |
| Technische Namen | bleiben: `/opt/modulstack`, `MODULSTACK_*`, Dienste `modulstack*`, Kopf `X-Modulstack-Signature` — sie gehören zum Core                                                                                            | `products/websuite` (bis 23.10.2026 `modulstack_app`, gilt über `aliases` weiter)                                                            |

## Versionen

**Getrennt seit 23.10.2026:** modulstack.app zählt in `core/core.json` (heute 1.3.1), WebSuite in
`products/websuite/product.json` (`"version": "0.8.1"`, `"stage": "beta"`) — WebSuite ist noch eine
Entwicklungsversion. Einstellungen → Über zeigt „WebSuite 0.8.1 · Beta“, die technischen Details den
Core. Releases und Updates laufen über die Tags `v1.3.x` im einen Repository `websuite-io/websuite`;
Core, WebSuite und jedes Modul reisen zusammen ([1.3.9 — Ein Repository](roadmap/v1-3-9/index.md), seit
30.10.2026 statt der Trennung aus [Core und WebSuite trennen](roadmap/v1-3-2/core-und-websuite.md)).

## Beim Schreiben

- **In der App und für Kunden** heißt es WebSuite — der Name kommt aus dem Produkt (`BRAND.name`, `{brand}` in Texten), nie fest im Markup ([Marke](frontend/marke.md)).
- **modulstack.app** nur, wo der Core gemeint ist: Entwickler-Doku (`docs/frontend/`, `docs/backend/`, `docs/konzept/`), Core-Roadmap, technische Details, Lizenz.
- **Ein Repository:** `websuite-io/websuite` enthält den Core (modulstack.app), alle Module und die Doku. Die früheren Repositories `modulstack-<name>-modul` und `modulstack` (Core allein) entfallen ([1.3.9](roadmap/v1-3-9/index.md)); fremde Module heißen im Store **Community**.
- Die frühere „neutrale Ausgabe“ *Modulstack Workspace* gibt es nicht mehr (entfallen am 20.10.2026).