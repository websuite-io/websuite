"""Die Meldungen von „Tickets per Mail“ auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel."""

en = {
    "Das stellt nur ein Administrator ein.": "Only an administrator sets this.",
    "'mailbox_ids' ist eine Liste.": "'mailbox_ids' is a list.",
    "Dieses Ticket gibt es nicht.": "This ticket does not exist.",
    "Zu diesem Ticket gibt es keine Mail, auf die man antworten könnte.": "There is no mail for this ticket to reply to.",
    "Ohne das Recht „Mails senden“ bleibt die Antwort im Ticket.": "Without the right “Send mails” the reply stays in the ticket.",
    "Senden gescheitert.": "Sending failed.",
    "{sent} gesendet, {pending} warten.": "{sent} sent, {pending} waiting.",
    "Per Mail antwortet nur, wer in der Oberfläche schreibt - nicht per API-Schlüssel oder MCP.":
        "Only replies written in the app go out by mail - not via API key or MCP.",
}

# Ticket 0.6
en.update({
    "'categories' ist eine Zuordnung Postfach → Kategorie.": "'categories' maps mailbox → category.",
    "Diese Kategorie gibt es nicht.": "This category does not exist.",
})
