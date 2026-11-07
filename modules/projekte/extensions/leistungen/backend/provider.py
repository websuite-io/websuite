"""Was die Erweiterung den Projekten sagt (`projekte/public`, `register_products`) - aus `leistungen/public`."""

from modules.leistungen.public import product_number, products_of_projects


class Products:
    def product_number(self, product_id) -> str | None:
        return product_number(product_id)

    def products_of_projects(self, project_ids) -> dict:
        return products_of_projects(project_ids)
