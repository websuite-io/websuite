"""
Woher ein Projekt sein Produkt kennt (Nummern Stufe 2, CRM 0.7).

Die Produkte (`P{n}`) fuehrt das Modul Leistungen; die Projekte kennen es nicht. Die Erweiterung
`projekte.leistungen` meldet sich hier an (`register_products` in `projekte/public`) und sagt zu
einer Produkt-Kennung die Nummer. Ohne sie (oder abgeschaltet) nimmt ein Projekt kein Produkt an.

Ein Anbieter hat:

- `product_number(product_id) -> str | None` - `"P1001"`, oder `None`, wenn es das Produkt nicht gibt;
- `products_of_projects(project_ids) -> {project_id: product_id}` - das Produkt, das alle Leistungen
  eines Projekts gemeinsam haben (fuer das Umstellen bestehender Projekte).
"""

from core.backend.registry.state import is_enabled

_PRODUCTS: dict = {}


def register_products(provider, *, module: str) -> None:
    """Der Anbieter der Produkte - gilt nur, solange `module` eingeschaltet ist."""
    _PRODUCTS["provider"], _PRODUCTS["module"] = provider, module


def provider():
    found = _PRODUCTS.get("provider")
    return found if found is not None and is_enabled(_PRODUCTS["module"]) else None
