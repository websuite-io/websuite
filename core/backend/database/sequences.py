"""
Die Zaehlung der Kennungen (`id`) nach einer Zeile mit Kennung von Hand.

Eine Zeile mit `pk=1` von Hand (die gemeinsame Einstellung, der gemeinsame Zaehler) bewegt unter
PostgreSQL die Zaehlung nicht - die naechste Zeile ohne Kennung bekaeme auch die 1 und scheiterte.
SQLite nimmt immer das Hoechste plus eins, dort tut `advance_sequence` nichts.
"""

from __future__ import annotations

from django.core.management.color import no_style
from django.db import connections, router


def advance_sequence(model) -> None:
    """Die Zaehlung von `model` hinter die hoechste Kennung stellen (PostgreSQL; sonst nichts)."""
    connection = connections[router.db_for_write(model)]
    statements = connection.ops.sequence_reset_sql(no_style(), [model])
    if statements:
        with connection.cursor() as cursor:
            for sql in statements:
                cursor.execute(sql)
