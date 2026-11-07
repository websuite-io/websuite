from django.apps import AppConfig


class ProjekteNocoDBConfig(AppConfig):
    """
    Aus NocoDB übernehmen - eine Erweiterung der Projekte (Nummern Stufe 4, CRM 0.7): die Tabelle
    „Projekte“ aus dem Spiegel der Erweiterung `crm.nocodb` wird zu Projekten mit `PR{Id}`, der
    Organisation `O{KontaktID}` und dem Produkt `P{ProduktID}`. Befehl:
    `manage.py projekte_nocodb_import [--probe]`.

    Gelesen wird über `crm/public` (`mirrored_records`), das Produkt über `leistungen/public` (darum
    `depends_on: leistungen`). Sie meldet nichts an: es gibt nur den Befehl, und der prüft, ob sie an ist.
    """

    name = "modules.projekte.extensions.nocodb.backend"
    label = "projekte_nocodb"
    verbose_name = "Projekte: NocoDB"
