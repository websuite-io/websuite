"""
`mail_received` - eine Mail ist abgeholt und gespeichert, fuer Erweiterungen (`mail/public`).

Gesendet nach dem Speichern, je neue empfangene Mail (`direction == "in"`), nicht fuer gesendete.
Argumente: `message` (ein `dict` aus `public.message_summary`). Erweiterungen verbinden sich mit
`connect_receiver(mail_received, …, module="<modul>.<name>")`; ein Fehler eines Empfaengers haelt den
Abruf nicht auf (`send_robust`).
"""

from django.dispatch import Signal

mail_received = Signal()
