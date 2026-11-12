# WebSuite

**WebSuite** ist das Produkt auf modulstack.app: Vertrieb, Schulung und Betrieb in einer
Oberfläche, für Kunden neben Libre Workspace. Was in `modules/` und `products/websuite/` liegt, ist
WebSuite; was in `core/` liegt, ist modulstack.app ([Namen](../namen.md)).

WebSuite zählt selbst: **0.8.1 (Beta)** in `products/websuite/product.json`, getrennt von der
Version des Core. Releases laufen bis zur Trennung der Repositories noch über die Tags des Core
([Core und WebSuite trennen](../roadmap/v1-3-2/core-und-websuite.md)).

## Was WebSuite festlegt

| Was | Wo | Seite |
|---|---|---|
| Die Module und welche Pflicht sind | `modules`, `required` in `product.json` | [Module](../module/index.md) |
| Name, Logos, Farbe | `brand` in `product.json`, `products/websuite/brand/` | [Marke WebSuite](marke.md) |
| Anmeldung über Libre Workspace | `oidc` in `product.json` | [Anmeldung über Libre Workspace](anmeldung-libre-workspace.md) |
| Rechtliches | `legal` in `product.json`, `licenses/` | [Marke WebSuite](marke.md#rechtliches) |
| Offene Endpunkte der Module | `products/websuite/security_contract.py` | [Sicherheit](../konzept/sicherheit.md) |
| Tests, die nur mit den Modulen gelten | `products/websuite/tests/` | — |
| Installation neben Libre Workspace | `get.sh`, `modules/libreworkspace/server/` | [WebSuite installieren](installation.md) |

Erweiterungen des Produkts (`products/websuite/extensions/`) gibt es noch keine; was heute noch im
Core steht und nur WebSuite braucht, zieht in Stufe 4 dorthin.

## Seiten

- [WebSuite installieren](installation.md) – `get.sh` auf dem Server von Libre Workspace
- [Editionen](editionen.md) – Community und Business, Schlüssel, Lizenzserver, Umzug
- [Anmeldung über Libre Workspace](anmeldung-libre-workspace.md)
- [Marke WebSuite](marke.md)
- [Von Hand testen](testen.md) – was auf dem Server, am Handy und mit Fremdsystemen geprüft werden muss
