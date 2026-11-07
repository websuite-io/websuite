from django.apps import AppConfig


class LeistungenNocoDBConfig(AppConfig):
    """
    Aus NocoDB übernehmen - eine Erweiterung der Leistungen (Nummern Stufe 4, CRM 0.7): die Tabellen
    „Produkte“, „Sales“ und „Abos“ aus dem Spiegel der Erweiterung `crm.nocodb` werden Produkte
    (`P{ProduktID}`) und Leistungen. Befehl: `manage.py leistungen_nocodb_import [--probe]`.

    Gelesen wird über `crm/public` (`mirrored_records`) - nie aus `crm.nocodb` selbst; das Projekt
    einer Leistung über `projekte/public` (darum `depends_on: projekte`). Geschrieben wird nur in die
    eigenen Tabellen. Sie meldet nichts an: es gibt nur den Befehl, und der prüft, ob sie an ist.
    """

    name = "modules.leistungen.extensions.nocodb.backend"
    label = "leistungen_nocodb"
    verbose_name = "Leistungen: NocoDB"
