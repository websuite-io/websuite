"""
Gespeicherte Ansichten der Listen - `/api/views` (Core 1.3.4, Formulare und Listen).

Eine Ansicht ist, was die Datentabelle ohnehin in der Adresse traegt (Filter, Suche, Sortierung),
dazu die ausgeblendeten Spalten - gespeichert unter einem Namen, je Liste (`list` = `storageKey`
der Datentabelle).

- **Persoenlich** legt jedes Konto an, sieht und aendert nur seine eigenen.
- **Fuer alle** (`shared`) legt nur ein Administrator an und aendert nur ein Administrator - wie
  die Links fuer alle unter Apps (`apps_api.may_change`). Jedes Konto sieht sie.
- **Keine Daten:** eine Ansicht enthaelt nur die Adresse einer Liste. Was sie zeigt, entscheidet
  beim Laden `/api/db` mit den Rechten dessen, der sie oeffnet - eine Ansicht fuer alle zeigt
  niemandem mehr, als er ohnehin sieht.
- **Nur mit Sitzung** (`SESSION_ONLY`): Ansichten sind Oberflaeche, kein Programm braucht sie.

Die Ansichten fuer alle gehen mit dem Anpassungspaket der Zusatzfelder (`custom_fields.import_definitions`).
"""

import re
import uuid

from django.db import transaction
from django.db.models import Q
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from .models import SavedView

router = Router(auth=django_auth)

LIST_KEY = re.compile(r"^[A-Za-z0-9_.:-]{1,120}\Z")
COLUMN = re.compile(r"^[A-Za-z0-9_.:-]{1,80}\Z")
#: Steuerzeichen, `#` und Leerzeichen gehoeren nicht in eine Adresse, die die Datentabelle selbst baut.
BAD_QUERY = re.compile(r"[\x00-\x20\x7f#]")
LIMITS = {"name": 80, "query": 2000, "hidden": 100, "per_list": 50}


def clean_view(spec) -> dict:
    """Eine Ansicht pruefen - aus der Oberflaeche oder dem Anpassungspaket."""
    if not isinstance(spec, dict):
        raise DataRuleError(tr("Eine Ansicht ist ein Objekt mit list, name, query und hidden."))
    key = spec.get("list")
    if not isinstance(key, str) or not LIST_KEY.match(key):
        raise DataRuleError(tr("Unbekannte Liste {list}.", list=repr(key)))
    name = spec.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > LIMITS["name"]:
        raise DataRuleError(tr("Eine Ansicht braucht einen Namen (höchstens {max} Zeichen).", max=LIMITS["name"]))
    query = spec.get("query") or ""
    if not isinstance(query, str) or len(query) > LIMITS["query"] or BAD_QUERY.search(query) or query.startswith("?"):
        raise DataRuleError(tr("Die Adresse der Ansicht ist ungültig."))
    hidden = spec.get("hidden") or []
    if not isinstance(hidden, list) or len(hidden) > LIMITS["hidden"] \
            or not all(isinstance(column, str) and COLUMN.match(column) for column in hidden):
        raise DataRuleError(tr("Die Spalten der Ansicht sind ungültig."))
    return {"list_key": key, "name": name.strip(), "query": query, "hidden": sorted(set(hidden))}


def readable_list(key: str, user) -> bool:
    """
    Darf dieses Konto die Liste sehen? Eine Liste heisst wie ihre Tabelle (eigene Tabellen) oder
    beginnt mit dem Namen ihres Moduls (`crm-organizations-list`, `kampagnen.leads`) - dann gilt
    dieselbe Pruefung wie vor `/api/db` (`custom_fields.readable`, Freigabe des Moduls). Listen des
    Core ohne Tabelle sind offen; eine Ansicht enthaelt keine Daten.
    """
    from core.backend import registry
    from core.backend.database import custom_fields
    from core.backend.database.custom_tables import ensure_current
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    ensure_current()  # die Gruppen eigener Tabellen auf dem Stand der Datenbank
    if key in registry.TABLES:
        return custom_fields.readable(key, user)
    module = re.split(r"[-.:]", key, maxsplit=1)[0]
    modules = {owner.split(".", 1)[0] for owner in dict(registry.TABLE_OWNERS).values()}
    if module == "core" or module not in modules:
        return True
    return is_enabled(module) and is_allowed(user, module)


def require_readable(key: str, user) -> None:
    if not readable_list(key, user):
        raise HttpError(404, tr("Unbekannte Liste {list}.", list=repr(key)))


def describe(view: SavedView, user) -> dict:
    return {"id": str(view.id), "list": view.list_key, "name": view.name, "query": view.query,
            "hidden": view.hidden or [], "shared": view.owner_id is None, "can_edit": may_change(user, view)}


def may_change(user, view: SavedView) -> bool:
    return view.owner_id == user.pk if view.owner_id else bool(user.is_staff)


def visible(user):
    return SavedView.objects.filter(Q(owner__isnull=True) | Q(owner=user))


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Ansichten für alle legt nur ein Administrator an."))


def saved(action):
    try:
        with transaction.atomic():
            return action()
    except DataRuleError as exc:
        raise HttpError(400, str(exc))


def save_shared_view(data: dict) -> SavedView:
    """Eine Ansicht fuer alle anlegen oder (gleiche Liste, gleicher Name) aendern - fuer das Paket."""
    view = SavedView.objects.filter(owner__isnull=True, list_key=data["list_key"], name=data["name"]).first()
    if view is None:
        return create(data, owner=None)
    view.query, view.hidden = data["query"], data["hidden"]
    view.save()
    return view


def create(data: dict, *, owner) -> SavedView:
    mine = SavedView.objects.filter(list_key=data["list_key"], owner=owner)
    if mine.filter(name=data["name"]).exists():
        raise DataRuleError(tr("Die Ansicht „{name}“ gibt es schon.", name=data["name"]))
    if mine.count() >= LIMITS["per_list"]:
        raise DataRuleError(tr("Höchstens {max} Ansichten je Liste.", max=LIMITS["per_list"]))
    return SavedView.objects.create(**data, owner=owner, position=mine.count())


def find(request, view_id: str) -> SavedView:
    """Eine Ansicht, die dieses Konto aendern darf - sonst 404 (fremde persoenliche) oder 403."""
    try:
        pk = uuid.UUID(str(view_id))
    except ValueError:
        raise HttpError(404, tr("Diese Ansicht gibt es nicht."))
    view = visible(request.user).filter(pk=pk).first()
    if view is None:
        raise HttpError(404, tr("Diese Ansicht gibt es nicht."))
    if not may_change(request.user, view):
        raise HttpError(403, tr("Ansichten für alle ändert nur ein Administrator."))
    return view


@router.get("")
def list_views(request, list: str = ""):  # noqa: A002 - der Name der Adresse
    """Die eigenen und die Ansichten fuer alle einer Liste - die fuer alle zuerst."""
    if not LIST_KEY.match(list):
        raise HttpError(400, tr("Unbekannte Liste {list}.", list=repr(list)))
    require_readable(list, request.user)
    views = visible(request.user).filter(list_key=list).order_by("owner_id", "position", "name")
    shared = [v for v in views if v.owner_id is None]
    mine = [v for v in views if v.owner_id is not None]
    return {"views": [describe(v, request.user) for v in shared + mine]}


@router.get("/shared")
def shared_views(request):
    """Alle Ansichten fuer alle - fuer das Anpassungspaket (nur Admins)."""
    require_admin(request)
    views = SavedView.objects.filter(owner__isnull=True).order_by("list_key", "position", "name")
    return {"views": [describe(v, request.user) for v in views]}


@router.post("")
def create_view(request, body: dict = Body(...)):
    """Eine eigene Ansicht anlegen; `shared: true` (fuer alle) nur ein Administrator."""
    shared = bool(body.get("shared"))
    if shared:
        require_admin(request)
    data = saved(lambda: clean_view(body))
    require_readable(data["list_key"], request.user)
    view = saved(lambda: create(data, owner=None if shared else request.user))
    return describe(view, request.user)


@router.patch("/{view_id}")
def update_view(request, view_id: str, body: dict = Body(...)):
    """Name, Adresse oder Spalten aendern - die eigene, oder als Admin eine fuer alle."""
    view = find(request, view_id)

    def change():
        data = clean_view({"list": view.list_key, "name": view.name, "query": view.query, "hidden": view.hidden,
                           **{k: v for k, v in body.items() if k in ("name", "query", "hidden")}})
        if data["name"] != view.name and SavedView.objects.filter(
                list_key=view.list_key, owner_id=view.owner_id, name=data["name"]).exists():
            raise DataRuleError(tr("Die Ansicht „{name}“ gibt es schon.", name=data["name"]))
        view.name, view.query, view.hidden = data["name"], data["query"], data["hidden"]
        view.save()
        return view

    return describe(saved(change), request.user)


@router.delete("/{view_id}")
def delete_view(request, view_id: str):
    view = find(request, view_id)
    view.delete()
    return {"deleted": True}
