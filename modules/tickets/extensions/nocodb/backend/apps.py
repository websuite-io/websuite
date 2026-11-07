from django.apps import AppConfig


class TicketsNocoDBConfig(AppConfig):
    """
    Aus NocoDB übernehmen - eine Erweiterung der Tickets (Nummern Stufe 4, CRM 0.7): die Tabelle
    „Tickets“ aus dem Spiegel der Erweiterung `crm.nocodb` wird zu Tickets in ihrem Projekt, mit der
    Nummer aus NocoDB (`13398-1002-2-1` → `…PR2T1`). Befehl: `manage.py tickets_nocodb_import [--probe]`.

    Gelesen wird über `crm/public`, das Projekt über `projekte/public` (darum `depends_on: projekte`);
    die Nummer im Projekt vergibt `projekte.tickets` - ohne sie verweigert der Befehl. Sie meldet nichts
    an: es gibt nur den Befehl, und der prüft, ob sie an ist.
    """

    name = "modules.tickets.extensions.nocodb.backend"
    label = "tickets_nocodb"
    verbose_name = "Tickets: NocoDB"
