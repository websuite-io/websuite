"""Was das Kunden-Portal anderen anbietet - vor allem seinen Erweiterungen."""

from modules.kundenportal.backend.access import (
    PortalScope,
    limit_downloads,
    limit_upload_bytes,
    portal_scope,
    portal_summaries,
    project_choices,
    register_export_part,
    register_invoice_source,
    register_portal_summary,
    register_project_source,
    register_upload_bytes,
)
from modules.kundenportal.backend.contact import portal_contact_summary
from modules.kundenportal.backend.events import customer_ticket_created, customer_ticket_parent
from modules.kundenportal.backend.notify import (
    done_mail_addresses,
    mail_customers,
    mail_wanted,
    register_done_mail_part,
    register_mail_kind,
)

__all__ = ["MODULE", "customer_ticket_created", "customer_ticket_parent",
           # Fuer die KI im Portal (KI 0.3, `kundenportal.ki`): jeder Bereich sagt in Worten, was ein Zugang
           # sieht (`register_portal_summary`), die KI liest alle (`portal_summaries`); dazu der
           # Ansprechpartner der Organisation (`portal_contact_summary`).
           "portal_summaries", "register_portal_summary", "portal_contact_summary",
           # Rechte je Zugang (0.5): jeder Endpunkt einer Erweiterung beginnt mit `portal_scope(request, …)`
           # statt `require_subject` und filtert danach. Welche Anliegen zu welchem Projekt und welche
           # Rechnungen zu welcher Leistung gehören, melden `kundenportal.projekte` und
           # `kundenportal.leistungen` an (`register_project_source`, `register_invoice_source`).
           "PortalScope", "portal_scope", "limit_downloads", "register_invoice_source", "register_project_source",
           # Eine Grenze in Bytes je Tag fuer alle Uploads eines Zugangs (1.0): ein Bereich mit Uploads meldet,
           # was er gezaehlt hat (`register_upload_bytes`), und prueft vor dem Ablegen (`limit_upload_bytes`).
           "limit_upload_bytes", "register_upload_bytes",
           # Eigene Daten mitnehmen (1.0): jeder Bereich legt seinen Teil ins ZIP (`register_export_part`).
           "register_export_part",
           # Die Projekte, die man Zugängen einer Organisation geben kann (etwa für Dokumente je Projekt).
           "project_choices",
           # Benachrichtigungen (0.6): eine Mail beim Erledigen statt zwei - eine Erweiterung haengt ihren
           # Teil an die Mail „erledigt“ (`register_done_mail_part`), fragt, wer sie bekommt
           # (`done_mail_addresses`), und schickt eigene Mails nur, wenn der Zugang sie will (`mail_wanted`).
           "done_mail_addresses", "mail_wanted", "register_done_mail_part",
           # Mails von Erweiterungen (30.10.2026): eine eigene Art anmelden, die jeder Zugang abschaltet
           # (`register_mail_kind`), und mit demselben Baustein schicken wie die Mails zu Anliegen (`mail_customers`).
           "mail_customers", "register_mail_kind"]

#: So heissen die Portal-Konten dieses Moduls (`require_subject(request, MODULE)`).
MODULE = "kundenportal"
