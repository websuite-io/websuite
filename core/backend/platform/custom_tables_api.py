"""
Eigene Tabellen verwalten - `/api/custom-tables` (Core 1.3.4, Stufe 4, Einstellungen → Eigene Tabellen).

- **Lesen** darf jedes Konto, aber nur die Tabellen, die es lesen darf (`custom_tables.level`) - fuer
  App-Menue und Seitenleiste „Daten“. Gruppen und Zahl der Datensaetze sehen nur Administratoren.
- **Anlegen, aendern, Anpassungspaket einspielen** nur Administratoren.
- **Loeschen** nur Administratoren, mit dem Namen der Tabelle als Bestaetigung (`confirm`); hat sie
  Datensaetze, nur frisch angemeldet - es vernichtet Daten.
- **Nur mit Sitzung** (`SESSION_ONLY` in `access.py`): ein erbeuteter Schluessel baut keine Tabellen um.
  Datensaetze lesen und schreiben Programme ueber `/api/db/t_<slug>` und MCP, mit den Gruppen der Tabelle.

Die Felder einer Tabelle sind Zusatzfelder und gehen ueber `/api/custom-fields` (`table = t_<slug>`).
"""

import uuid

from django.db import transaction
from django.db.models import Count
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database import custom_tables
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from .models import CustomRecord, CustomTable

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Eigene Tabellen ändert nur ein Administrator."))


def table_or_404(table_id: str) -> CustomTable:
    try:
        pk = uuid.UUID(str(table_id))
    except ValueError:
        raise HttpError(404, tr("Diese Tabelle gibt es nicht."))
    definition = CustomTable.objects.filter(pk=pk).first()
    if definition is None:
        raise HttpError(404, tr("Diese Tabelle gibt es nicht."))
    return definition


def saved(action):
    """Eine Regel (`DataRuleError`) als 400 mit ihrem Satz - und die Registry wieder auf dem Stand."""
    try:
        with transaction.atomic():
            return action()
    except DataRuleError as exc:
        custom_tables.ensure_current(force=True)
        raise HttpError(400, str(exc))


@router.get("")
def list_tables(request):
    """Die eigenen Tabellen, die dieses Konto lesen darf - Admins alle, mit Gruppen und Zahl der Datensaetze."""
    custom_tables.ensure_current()
    counts = None
    if request.user.is_staff:
        counts = {row["table"]: row["n"] for row in CustomRecord.objects.values("table").annotate(n=Count("id"))}
    out = [custom_tables.describe(d, request.user, counts=counts) for d in CustomTable.objects.all()
           if custom_tables.level(d, request.user) is not None]
    return {"tables": out}


@router.post("")
def create_table(request, body: dict = Body(...)):
    require_admin(request)
    definition = saved(lambda: custom_tables.save_definition(body))
    return custom_tables.describe(definition, request.user, counts={})


@router.post("/import")
def import_package(request, body: dict = Body(...)):
    """
    Ein Anpassungspaket mit eigenen Tabellen (YAML, im Browser gelesen): Tabellen, ihre Felder,
    Pruefungen und Ansichten - nie Datensaetze. Neues kommt hinzu, Vorhandenes (gleicher Name) wird
    geaendert, geloescht wird nichts. Alles oder nichts.
    """
    require_admin(request)
    try:
        return custom_tables.import_package(body.get("tables"), body.get("fields"), body.get("checks"),
                                            body.get("views"))
    except DataRuleError as exc:
        raise HttpError(400, str(exc))


# Nach `/import`: sonst faengt `/{table_id}` dessen Adresse ab.
@router.patch("/{table_id}")
def update_table(request, table_id: str, body: dict = Body(...)):
    require_admin(request)
    definition = table_or_404(table_id)
    definition = saved(lambda: custom_tables.save_definition(body, existing=definition))
    return custom_tables.describe(definition, request.user, counts={definition.id: definition.records.count()})


@router.delete("/{table_id}")
def delete_table(request, table_id: str, body: dict = Body(...)):
    """
    Eine Tabelle samt Feldern, Werten, Pruefungen, Ansichten und Datensaetzen loeschen. `confirm` muss
    ihr Name sein (`t_…`); mit Datensaetzen nur frisch angemeldet.
    """
    require_admin(request)
    definition = table_or_404(table_id)
    if body.get("confirm") != definition.name:
        raise HttpError(400, tr("Zum Löschen den Namen der Tabelle eingeben: {name}", name=definition.name))
    if definition.records.exists():
        require_recent_login(request)
    count = saved(lambda: custom_tables.delete_table(definition))
    return {"deleted": True, "records": count}
