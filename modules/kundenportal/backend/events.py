"""
`customer_ticket_created` - ein Kunde hat im Portal ein Anliegen angelegt; davor
`customer_ticket_parent` - woran es hängt, für seine Nummer.

Fuer Erweiterungen, die daran etwas haengen - etwa `kundenportal.projekte` das gewaehlte
Projekt. Gesendet in derselben Transaktion wie das Anlegen: wirft ein Empfaenger `ValueError`,
wird nichts angelegt, und der Kunde bekommt die Meldung (400). Argumente: `organization_id`,
`ticket_id`, `data` (der Rumpf der Anfrage), `company_id` (das Unternehmen des Zugangs, Core 1.3.5
Stufe 4 - ein Projekt nur aus diesem). Erreichbar ueber `modules/kundenportal/public/`.
"""

from django.dispatch import Signal

customer_ticket_created = Signal()

#: Vor dem Anlegen: was vor der Nummer stehen soll (`O3305PR1` statt `O3305`), wenn ein Empfänger
#: es weiß - etwa `kundenportal.projekte` aus dem gewählten Projekt. Argumente: `organization_id`,
#: `data`, `company_id`. Die erste nicht leere Antwort gilt; geprüft wird sie in `create_customer_ticket`.
customer_ticket_parent = Signal()
