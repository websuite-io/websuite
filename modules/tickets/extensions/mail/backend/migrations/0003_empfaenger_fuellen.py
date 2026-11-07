"""Bestehende Tickets aus einer Mail: Empfaenger der Antworten aus der ersten empfangenen Mail."""

from django.db import migrations


def _domain(address: str) -> str:
    return address.rsplit("@", 1)[-1].lower() if "@" in (address or "") else ""


def fill(apps, schema_editor):
    Ticket = apps.get_model("tickets", "Ticket")
    Link = apps.get_model("mail", "Link")
    MailTicket = apps.get_model("tickets_mail", "MailTicket")
    for ticket_id in Ticket.objects.filter(external_source="mail").values_list("pk", flat=True):
        if MailTicket.objects.filter(ticket_id=str(ticket_id)).exists():
            continue
        link = (Link.objects.filter(target="tickets.ticket", target_id=str(ticket_id), message__direction="in",
                                    message__automatic=False)
                .select_related("message").order_by("message__created_at").first())
        if link is None:
            continue
        message = link.message
        same = message.reply_to and _domain(message.reply_to) == _domain(message.from_addr)
        MailTicket.objects.create(ticket_id=str(ticket_id), mailbox_id=str(message.mailbox_id),
                                  message_id=str(message.pk), recipient=message.reply_to if same else message.from_addr)


class Migration(migrations.Migration):
    dependencies = [
        ("tickets_mail", "0002_empfaenger"),
        ("tickets", "0011_fristen_je_unternehmen"),
        ("mail", "0003_absender_pruefen"),
    ]

    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
