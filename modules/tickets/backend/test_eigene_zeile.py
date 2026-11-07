"""
Eigene Einstellungen eines Unternehmens neben der gemeinsamen Zeile `pk=1` (Core 1.3.5, Stufe 6).

Unter PostgreSQL bewegt eine Zeile mit `pk=1` von Hand die Zaehlung der Kennungen nicht: die erste
eigene Zeile bekam auch die 1 und scheiterte (`advance_sequence` im Core). SQLite zaehlt immer ab dem
Hoechsten - dort liefen diese Tests auch vorher; scheitern wuerden sie mit `npm run test:postgres`.
"""

import pytest

from core.backend.platform.models import Company

from .models import TicketRouting, TicketSla


@pytest.fixture
def zweite(db):
    return Company.objects.create(name="OpenMoto", short="OM", position=1)


def test_eigene_zeile_nach_der_gemeinsamen(zweite):
    shared = TicketSla.shared()
    own = TicketSla.editable(zweite.pk)
    assert shared.pk == 1 and own.pk != 1 and own.company_id == zweite.pk
    # Auch eine Zeile, die jemand direkt anlegt, bekommt eine freie Kennung.
    TicketRouting.shared()
    assert TicketRouting.objects.create(company=zweite).pk != 1


def test_gemeinsame_zeile_aus_einer_sicherung(zweite):
    """Die gemeinsame Zeile kam von aussen (Migration, Sicherung) - `shared()` hat nichts angelegt."""
    TicketSla.objects.create(pk=1, company=None, enabled=True)
    own = TicketSla.editable(zweite.pk)
    assert own.pk != 1 and own.enabled is True
    assert TicketSla.effective(zweite.pk).pk == own.pk
