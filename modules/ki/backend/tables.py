"""
Die Tabellen der KI - je Konto (`scope="owner"`): jedes Konto sieht nur seine Unterhaltungen.

Angemeldet vor allem fuer die Sicherung des Kontos (`backup_io.py`), die nur Tabellen aus der
Registry kennt. Lesen nur mit dem Recht `ki.chat` (`read_right`). Geschrieben wird ueber
`/api/ki` (Sitzung, nie Schluessel, mit Bremse und Grenzen): Nachrichten gehen ueber `/api/db` nur
lesen (`access`, 403 beim Schreiben) - sonst waere `/api/db` ein zweiter Weg in den Verlauf, der dem
Modell vorgelegt wird. An einer Unterhaltung aendert `/api/db` nur den Titel; das Modell waehlt
`/api/ki` (nur Modelle des Dienstes).
"""

from core.backend.database.tables import Table

from .models import Conversation, Message


def only_read(user) -> str:
    """Nachrichten schreibt nur `/api/ki` - ueber `/api/db` (auch MCP, Schluessel) nur lesen."""
    return "read"

TABLES = {
    "ki_conversations": Table(
        Conversation,
        ("id", "user_id", "created_at", "updated_at", "title", "model"),
        readonly=("id", "user_id", "created_at", "updated_at", "model"),
        read_right="ki.chat",
        search=("title",),
    ),
    "ki_messages": Table(
        Message,
        ("id", "user_id", "created_at", "conversation_id", "role", "content"),
        readonly=("id", "user_id", "created_at"),
        read_right="ki.chat",
        search=("content",),
        access=only_read,
    ),
}
