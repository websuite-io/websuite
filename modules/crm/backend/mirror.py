"""
Gespiegelte Tabellen eines anderen Systems lesen (Nummern Stufe 4, CRM 0.7).

Der Spiegel der NocoDB-Tabellen (Sales, Projekte, Abos, Tickets …) gehoert der Erweiterung
`crm.nocodb`. Andere Erweiterungen - `leistungen.nocodb`, `projekte.nocodb`, `tickets.nocodb` -
wollen daraus uebernehmen, duerfen aber nicht aus einer Erweiterung importieren. Darum meldet sich
`crm.nocodb` hier an (`register_mirror` in `crm/public`), und die anderen fragen `mirrored_records`.

Ein Anbieter hat `records(table) -> list[dict]`, je Zeile:

- `id` - die Id drueben (Text), `title` - ihr Anzeigewert, `data` - alle Felder wie gespiegelt;
- `created_at`, `updated_at` - aus dem Spiegel, wie `data` sie nennt (`CreatedAt`), sonst leer;
- `organization_ids` - die Organisationen der Leads, mit denen die Zeile verknuepft ist (Text, ohne
  doppelte, in fester Reihenfolge).

Ohne Anbieter, oder wenn er abgeschaltet ist, gibt es nichts (`None`) - aus heisst aus.
"""

from core.backend.registry.state import is_enabled

_MIRROR: dict = {}


def register_mirror(provider, *, module: str) -> None:
    """Wer den Spiegel fuehrt - gilt nur, solange `module` eingeschaltet ist."""
    _MIRROR["provider"], _MIRROR["module"] = provider, module


def mirror_module() -> str:
    """Wer sich angemeldet hat (`crm.nocodb`) - leer, wenn niemand."""
    return _MIRROR.get("module", "")


def mirrored_records(table: str) -> list[dict] | None:
    """Die Zeilen einer gespiegelten Tabelle - `None`, wenn es keinen (eingeschalteten) Spiegel gibt."""
    provider = _MIRROR.get("provider")
    if provider is None or not is_enabled(_MIRROR["module"]):
        return None
    return provider.records(table)
