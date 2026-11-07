"""
`/api/kpi` - Auswertungen rechnen und speichern.

Wer das Modul erreicht, entscheidet die Freigabe je Modul (`module_gate.py`, Vorgabe nur
Administratoren). Nach Personen (`actor`) auswerten nur mit dem Recht `kpi.people`.

Je Unternehmen (Core 1.3.5, Stufe 6): gerechnet wird nur ueber Ereignisse der Unternehmen, die das
Konto gerade sieht - das gewaehlte (Umschalter, `X-Company`), unter „Alle“ alle eigenen - und die
ohne Unternehmen. Die Auswertung selbst (Name, Beschreibung) ist fuer alle dieselbe.
"""

from django.db.models import Q
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database import companies
from core.backend.platform import event_query
from core.backend.registry.rights import has_right

from .models import Insight
from core.backend.i18n import tr

router = Router(auth=django_auth)


def people(request) -> bool:
    return has_right(request.user, "kpi.people")


def insight_info(insight: Insight, request) -> dict:
    return {"id": str(insight.id), "name": insight.name, "spec": insight.spec, "shared": insight.shared,
            "mine": insight.user_id == request.user.pk, "updated_at": insight.updated_at.isoformat()}


def visible(request):
    return Insight.objects.filter(Q(shared=True) | Q(user=request.user))


def editable(request, insight_id) -> Insight:
    insight = visible(request).filter(pk=insight_id).first()
    if insight is None:
        raise HttpError(404, tr("Diese Auswertung gibt es nicht."))
    if insight.user_id != request.user.pk and not request.user.is_staff:
        raise HttpError(403, tr("Ändern darf nur, wer sie angelegt hat, oder ein Administrator."))
    return insight


def computed(spec, request) -> dict:
    try:
        return event_query.run(spec, people=people(request), companies=companies.visible_ids(request.user),
                               user=request.user)
    except event_query.QueryError as error:
        raise HttpError(400, str(error)) from error


@router.get("/kinds")
def kinds(request):
    """Was im Ereignisspeicher steht - fuer den Baukasten, mit den Feldern je Art."""
    return {"kinds": event_query.kinds(companies=companies.visible_ids(request.user), user=request.user),
            "people": people(request)}


@router.get("/templates")
def templates(request):
    """Vorlagen fuer die eingeschalteten Module, die das Konto sieht - mit einem Klick eine Auswertung."""
    from .templates import available

    return {"templates": available(request.user)}


@router.post("/query")
def query(request, spec: dict = Body(...)):
    return computed(spec, request)


# `{uuid:…}`: eine Kennung ist eine UUID - so bleiben `/insights/charts`, `/insights/dashboards` … unter
# demselben Praefix frei fuer die Erweiterung Frappe Insights (`extensions/insights/`).
@router.get("/insights")
def list_insights(request):
    return {"insights": [insight_info(i, request) for i in visible(request)]}


def checked(body: dict, request) -> tuple[str, dict]:
    name = str(body.get("name") or "").strip()[:200]
    spec = body.get("spec")
    if not name:
        raise HttpError(400, tr("Der Name fehlt."))
    computed(spec, request)  # rechnet einmal: eine Beschreibung, die nicht geht, wird nicht gespeichert
    return name, spec


@router.post("/insights")
def create_insight(request, body: dict = Body(...)):
    name, spec = checked(body, request)
    insight = Insight.objects.create(name=name, spec=spec, user=request.user, shared=body.get("shared") is not False)
    return insight_info(insight, request)


@router.get("/insights/{uuid:insight_id}")
def get_insight(request, insight_id: str):
    insight = visible(request).filter(pk=insight_id).first()
    if insight is None:
        raise HttpError(404, tr("Diese Auswertung gibt es nicht."))
    return {**insight_info(insight, request), "result": computed(insight.spec, request)}


@router.put("/insights/{uuid:insight_id}")
def update_insight(request, insight_id: str, body: dict = Body(...)):
    insight = editable(request, insight_id)
    insight.name, insight.spec = checked(body, request)
    if "shared" in body:
        insight.shared = body["shared"] is not False
    insight.save()
    return insight_info(insight, request)


@router.delete("/insights/{uuid:insight_id}")
def delete_insight(request, insight_id: str):
    editable(request, insight_id).delete()
    return {"ok": True}
