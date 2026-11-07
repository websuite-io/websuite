"""
Der Ordner einer Organisation in einer Ablage - fuer andere Module lesbar (CRM 0.7).

Den Nextcloud-Ordner am Kunden fuehrt die Erweiterung `crm.nextcloud`. Andere - die Tickets mit
Deck legen dort Anhaenge ab - duerfen nicht aus einer Erweiterung importieren. Darum meldet sich
`crm.nextcloud` hier an (`register_folder_provider` in `crm/public`), und die anderen fragen
`organization_folder` - nach dem Muster des Spiegels (`mirror.py`).

Ein Anbieter hat `folder(organization_id) -> dict | None`:

- `connection_id` - die Verbindung (Art `nextcloud`), in deren Ablage der Ordner liegt;
- `path` - der Pfad in den Dateien des Benutzers der Verbindung, mit `/` vorn, ohne `/` hinten;
- `url` - wo man ihn im Browser oeffnet.

Ohne Anbieter, wenn er abgeschaltet ist oder die Organisation keinen Ordner hat: `None` - aus
heisst aus.
"""

from core.backend.registry.state import is_enabled

_PROVIDER: dict = {}


def register_folder_provider(provider, *, module: str) -> None:
    """Wer die Ordner der Organisationen fuehrt - gilt nur, solange `module` eingeschaltet ist."""
    _PROVIDER["provider"], _PROVIDER["module"] = provider, module


def organization_folder(organization_id) -> dict | None:
    """Der Ordner der Organisation - `None` ohne (eingeschalteten) Anbieter oder ohne Ordner."""
    provider = _PROVIDER.get("provider")
    if provider is None or not organization_id or not is_enabled(_PROVIDER["module"]):
        return None
    return provider.folder(organization_id)
