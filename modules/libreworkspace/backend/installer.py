"""
Libre Workspace als Installer fuer App-Vorlagen der Module (`register_app_installer`).

Eine Vorlage (Compose-Datei, Subdomain, Port) wird bei der Erweiterung eine **eigene App**
(`POST /apps/`, `custom_app.py`): ein Modulordner mit Setup- und Entfernen-Skript, Caddy-Block
fuer `<subdomain>.<domain>`. Installiert wird wie jede App ueber die Warteschlange
(`POST /apps/<id>/action/`), als root, mit Fortschritt im Aufgaben-Center. Danach meldet die
App-Quelle sie mit `app_id` = Kennung, und das Modul der Vorlage findet sie.

Gibt es die App schon (eine fruehere Installation scheiterte), wird nur neu installiert - mit der
Compose-Datei von damals.
"""

from __future__ import annotations

import json

from core.backend.registry import AppInstallError

from . import client
from core.backend.i18n import tr


def _error(response) -> tuple[str, str]:
    try:
        data = (response.json() or {}).get("error") or {}
    except ValueError:
        return "", (response.text or "")[:200]
    fields = data.get("fields") or {}
    detail = str(data.get("detail") or "")
    if fields:
        detail = "; ".join(f"{name}: {' '.join(map(str, problems))}" for name, problems in fields.items())
    return str(data.get("code") or ""), detail[:300] or f"Libre Workspace antwortet mit {response.status_code}."


def _post(path: str, body: dict):
    try:
        return client.forward("POST", path, body=json.dumps(body).encode(), content_type="application/json")
    except client.ExtensionError as error:
        raise AppInstallError(str(error), status=error.status) from error


def _detail(app_id: str) -> dict | None:
    try:
        response = client.forward("GET", f"apps/{app_id}/")
    except client.ExtensionError as error:
        raise AppInstallError(str(error), status=error.status) from error
    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise AppInstallError(_error(response)[1], status=502)
    return response.json()


def state(app_id: str) -> str:
    app = _detail(app_id)
    if app is None:
        return "missing"
    if app.get("installed"):
        return "installed"
    if app.get("busy") or app.get("task"):
        return "installing"
    return "missing"


def install(spec: dict) -> dict:
    app = _detail(spec["id"])
    if app is not None and app.get("installed"):
        raise AppInstallError(tr("Die App ist auf dem Server schon installiert."), code="installed")
    if app is None:
        created = _post("apps/", {
            "id": spec["id"], "name": spec["name"], "description": spec.get("description") or "",
            "author": "WebSuite", "source": "compose", "compose": spec["compose"], "expose": True,
            "subdomain": spec["subdomain"], "port": spec["port"],
            "ram_mb": int(spec.get("ram_mb") or 0), "disk_mb": int(spec.get("disk_mb") or 0),
        })
        if created.status_code >= 400:
            code, detail = _error(created)
            raise AppInstallError(tr("Libre Workspace legt die App nicht an: {detail}", detail=detail), code=code)
    queued = _post(f"apps/{spec['id']}/action/", {"action": "install", "force": bool(spec.get("force"))})
    if queued.status_code >= 400:
        code, detail = _error(queued)
        if code == "hardware_insufficient":
            raise AppInstallError(tr("Der Server hat zu wenig Arbeitsspeicher oder Platz für diese App."), code="hardware")
        raise AppInstallError(detail, code=code)
    return {"task": (queued.json() or {}).get("task")}
