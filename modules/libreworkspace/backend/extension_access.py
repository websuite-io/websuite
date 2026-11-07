"""
Lesen bei der Erweiterung auf dem Server - fuer die Erweiterungen dieses Moduls (`public/`).

`libreworkspace.cockpit` fragt den Zustand von Cockpit, `libreworkspace.protokoll` das Protokoll.
Sie bekommen JSON oder eine `ExtensionUnavailable` mit einem Text fuer die Oberflaeche - ohne
Adresse, Schluessel oder Ausnahme dahinter - und dem Status fuer den Browser.
"""

from core.backend.i18n import tr

from . import client


class ExtensionUnavailable(Exception):
    def __init__(self, message: str, status: int = 503):
        super().__init__(message)
        self.status = status


def extension_get(path: str, **params) -> dict:
    """``GET /api/v2/<path>`` bei der Erweiterung, nur lesend."""
    try:
        return client.get(path, **params)
    except client.ExtensionError as exc:
        if exc.status == 404:
            raise ExtensionUnavailable(
                tr("Die Erweiterung auf dem Server kennt das noch nicht – bitte aktualisieren."), 404) from exc
        if exc.status == 502:
            raise ExtensionUnavailable(tr("Libre Workspace lehnt den Schlüssel ab."), 502) from exc
        if not client.configured():
            raise ExtensionUnavailable(tr("Die Verbindung zu Libre Workspace ist nicht eingerichtet.")) from exc
        raise ExtensionUnavailable(tr("Libre Workspace ist gerade nicht erreichbar.")) from exc
