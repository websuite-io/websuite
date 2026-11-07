from django.apps import AppConfig


class ProdukteAnProjektenConfig(AppConfig):
    """
    Produkte an Projekten - eine Erweiterung der Projekte (Nummern Stufe 2, CRM 0.7): beim Anlegen
    eines Projekts ein Produkt aus dem Modul Leistungen waehlen; seine Nummer (`P1001`) steht dann in
    der Projektnummer (`O10012P1001PR4`).

    Warum eine Erweiterung: die Leistungen kennen die Projekte nicht (sie speichern nur eine
    Projekt-Kennung, gewaehlt ueber einen Platz der Projekte), und die Projekte sollen ohne die
    Leistungen laufen. Wer beide verbindet, braucht beide - das ist diese Erweiterung
    (`depends_on: leistungen`), wie `projekte.tickets` fuer die Tickets. So entsteht kein Ring in
    `depends_on`.
    """

    name = "modules.projekte.extensions.leistungen.backend"
    label = "projekte_leistungen"
    verbose_name = "Projekte: Produkte"

    def ready(self):
        from modules.projekte.public import register_products

        from .provider import Products

        register_products(Products(), module="projekte.leistungen")
