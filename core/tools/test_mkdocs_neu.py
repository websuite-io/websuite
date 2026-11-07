"""„Neu in dieser Version“: was der Doku-Bau für das Fenster „Neu in …“ liest."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mkdocs_hooks import new_in_version  # noqa: E402

PAGE = """# CRM 0.6

## Neu in dieser Version

- **Neu:** **Pipeline als Tafel:** Leads [ziehen](x.md) wie Karten
- **Behoben:** **Filter:** vergaß die `Sortierung`

### Backend

- **Neu:** **Tabelle crm_pipeline:** mit Spalte stage

## Punkte

- **Neu:** zählt nicht
"""


def test_zeilen_mit_ueberschrift_und_backend():
    assert new_in_version(PAGE) == [
        {"kind": "new", "text": "**Pipeline als Tafel:** Leads ziehen wie Karten"},
        {"kind": "fixed", "text": "**Filter:** vergaß die Sortierung"},
        {"kind": "new", "text": "**Tabelle crm_pipeline:** mit Spalte stage", "area": "backend"},
    ]


def test_ohne_abschnitt_nichts():
    assert new_in_version("# Seite\n\n- **Neu:** nicht im Abschnitt") == []
