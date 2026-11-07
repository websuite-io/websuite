"""Die Telefonregel - dieselben Beispiele prueft `frontend/lib/phone.test.ts`."""

import pytest

from .phone import check, dial, display

BEISPIELE = [
    # (land, vorwahl, nummer, durchwahl) -> (tel-link, anzeige)
    (("+49", "30", "1234567", ""), ("tel:+49301234567", "+49 30 1234567")),
    (("+49", "30", "1234567", "12"), ("tel:+49301234567;ext=12", "+49 30 1234567-12")),
    (("+49", "151", "23456789", ""), ("tel:+4915123456789", "+49 151 23456789")),
    (("+43", "1", "5875432", ""), ("tel:+4315875432", "+43 1 5875432")),
]


@pytest.mark.parametrize("teile, erwartet", BEISPIELE)
def test_waehlen_und_anzeigen(teile, erwartet):
    assert check(*teile) == []
    assert (dial(*teile), display(*teile)) == erwartet


@pytest.mark.parametrize(
    "teile",
    [
        ("+49", "030", "1234567", ""),   # fuehrende Null in der Vorwahl
        ("49", "30", "1234567", ""),     # Land ohne Plus
        ("+49", "30", "123 4567", ""),   # Leerzeichen in der Nummer
        ("+49", "30", "", ""),           # Vorwahl ohne Nummer
        ("+0", "30", "1234567", ""),     # Land mit 0
    ],
)
def test_falsche_teile_werden_gemeldet_und_nicht_gewaehlt(teile):
    assert check(*teile)
    assert dial(*teile) == ""


def test_keine_nummer_ist_kein_fehler():
    assert check("+49", "", "", "") == []
    assert dial("+49", "", "", "") == ""
