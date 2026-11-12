"""
Der Weg nach aussen: ein HTTP-Client fuer Anbindungen (NocoDB, Nextcloud, …).

Bis Core 0.8 konnte das Backend nicht nach aussen sprechen. Jetzt gibt es genau
einen Weg dafuer, und jedes Modul nimmt ihn statt eines eigenen:

    from core.backend.outbound import OutboundError, request

    response = request("GET", "https://nocodb.example/api/v2/tables", purpose="crm.nocodb",
                       headers={"xc-token": token})

Was er mitbringt, damit nicht jedes Modul es vergisst:

- **Zeitlimits** - ein haengender Dienst haelt keinen Request ewig fest.
- **Wiederholung** bei Netzfehlern und 502/503/504, mit Pause dazwischen - aber
  nur fuer Methoden, die man gefahrlos wiederholen kann. Ein POST wird nur mit
  `retry=True` wiederholt; sonst legte ein wackliges Netz Datensaetze doppelt an.
- **Ein Protokoll** (`OutboundCall`, im Admin): Ziel, Status, Dauer, Fehler -
  nie Inhalt, Header oder Abfrage, dort stehen Zugangsdaten.
- **Durchreichen** grosser Antworten (`stream`), ohne sie ganz in den Speicher zu laden.
- **Eine Fehlerart** (`OutboundError`), die Netzfehler und Fehlerstatus gleich
  behandelt, mit einer Meldung, die man einem Menschen zeigen kann.
"""

from .client import DemoBlocked, OutboundError, PracticeBlocked, PrivateTarget, check_never, check_public, request, stream

__all__ = ["DemoBlocked", "OutboundError", "PracticeBlocked", "PrivateTarget", "check_never", "check_public", "request", "stream"]
