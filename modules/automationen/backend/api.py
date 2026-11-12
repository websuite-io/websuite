"""
`/api/automationen` - Katalog und eingespielte Automationen. Nur fuer Administratoren.

- `GET /api/automationen` - Programme (verbunden?), Katalog, eingespielte Automationen.
- `POST /api/automationen/installed` `{template, provider}` - einspielen: im Programm anlegen und
  einschalten, dann das Abonnement im Core fuer ihre Ereignisse. Fehlt im Programm noch etwas
  (n8n schaltet einen Workflow ohne Mail-Zugang nicht ein), bleibt sie aus, mit `problem`; das
  Abonnement ruht dann. Scheitert das Abonnement, wird der Workflow wieder entfernt.
- `PUT /api/automationen/installed/{id}` `{active}` - ein- oder ausschalten, im Programm und im Core.
- `DELETE /api/automationen/installed/{id}` - im Programm entfernen, Abonnement loeschen.
- `POST /api/automationen/installed/{id}/update` - auf die neue Fassung der Vorlage: unveraendert im
  Programm (Pruefsumme gleich) wird sie ersetzt; veraendert bleibt die alte ausgeschaltet stehen
  (als „alte Fassung“) und die neue kommt daneben - nichts, was jemand dort geaendert hat, geht
  verloren.
- `GET /api/automationen/runs` - der letzte Lauf jeder Automation; `GET …/installed/{id}/runs` die
  letzten zehn. Kommt aus dem Programm; ist es nicht erreichbar, steht der Fehler dabei.
- `GET /api/automationen/external` - was in den Programmen selbst angelegt ist (`Provider.external`,
  etwa Benachrichtigungen in Frappe), je Programm; `PUT …/external/{provider}/{id}` `{enabled}`
  schaltet eine davon - nur frisch angemeldet, in beide Richtungen: was dort laeuft, ist nicht
  unseres.
"""

import logging

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.platform import events
from core.backend.platform.access import digest, new_secret, public_url
from core.backend.platform.models import ApiKey, Webhook
from core.backend.registry.activation import parse_version
from core.backend.registry.state import is_enabled

from .models import Automation
from .providers import PROVIDERS, Context, External, Provider, ProviderError, Template, read_templates
from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

log = logging.getLogger(__name__)

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Automationen richtet nur ein Administrator ein."))


def providers() -> list[Provider]:
    """Die Programme, deren Erweiterung eingeschaltet ist."""
    return [p for p in PROVIDERS.values() if not p.module or is_enabled(p.module)]


def provider(name: str) -> Provider:
    found = next((p for p in providers() if p.name == name), None)
    if found is None:
        raise HttpError(404, tr("Das Programm {name} ist nicht eingeschaltet.", name=repr(name)))
    return found


def missing(template: Template) -> list[str]:
    return [module for module in template.needs if not is_enabled(module)]


def template_info(template: Template, installed: set) -> dict:
    return {"id": template.id, "provider": template.provider, "version": template.version,
            "module": template.id.split(".", 1)[0], "needs": list(template.needs), "events": list(template.events),
            "setup": list(template.setup), "installed": (template.provider, template.id) in installed}


def newer(template: Template | None, automation: Automation) -> bool:
    if template is None or not template.version:
        return False
    try:
        return parse_version(template.version) > parse_version(automation.version or "0")
    except Exception:  # noqa: BLE001 - eine unlesbare Version bietet kein Update an
        return False


def automation_info(automation: Automation, prov: Provider | None, template: Template | None = None) -> dict:
    hook = Webhook.objects.filter(pk=automation.webhook_id).first() if automation.webhook_id else None
    edit_url = ""
    if prov is not None:
        try:
            edit_url = prov.edit_url(automation.remote_id)
        except ProviderError:
            edit_url = ""
    return {
        "id": automation.pk, "template": automation.template, "provider": automation.provider,
        "version": automation.version, "remote_id": automation.remote_id, "active": automation.active,
        "problem": automation.problem,
        "latest_version": template.version if template else automation.version,
        "update_available": newer(template, automation),
        "has_runs": bool(prov and prov.runs),
        # Eine eigene Regel der WebSuite statt eines Workflows im Programm (`Provider.extra["rules"]`).
        "local": bool(prov and prov.extra.get("rules")),
        "available": prov is not None, "edit_url": edit_url,
        "webhook": None if hook is None else {
            "id": str(hook.pk), "enabled": hook.enabled, "last_delivery_at":
                hook.last_delivery_at.isoformat() if hook.last_delivery_at else None,
            "last_delivery_ok": hook.last_delivery_ok, "failures": hook.failures,
            "disabled_reason": hook.disabled_reason,
        },
        "created_at": automation.created_at.isoformat(),
    }


def overview() -> dict:
    found = providers()
    by_name = {p.name: p for p in found}
    automations = list(Automation.objects.all())
    installed = {(a.provider, a.template) for a in automations}
    catalog, templates = [], {}
    for prov in found:
        try:
            for t in read_templates(prov):
                templates[(prov.name, t.id)] = t
                if not missing(t):
                    catalog.append(template_info(t, installed))
        except (OSError, ValueError):
            log.exception("Vorlagen von %s", prov.name)
    return {
        "providers": [{"name": p.name, "label": p.label, "ready": _ready(p)} for p in found],
        "catalog": catalog,
        "automations": [automation_info(a, by_name.get(a.provider), templates.get((a.provider, a.template)))
                        for a in automations],
    }


def _ready(prov: Provider) -> bool:
    try:
        return bool(prov.ready())
    except Exception:  # noqa: BLE001 - ein Programm, das sich nicht pruefen laesst, ist nicht bereit
        log.exception("ready() von %s", prov.name)
        return False


def provider_error(error: ProviderError) -> HttpError:
    return HttpError(502, str(error))


#: Das Dienstkonto, mit dem die Programme (n8n, Activepieces) die WebSuite aufrufen (Core 1.3.8).
SERVICE_LABEL = "Automationen"


def context(request, template: Template | None = None) -> Context:
    """
    Der Schluessel gehoert dem Dienstkonto „Automationen“ (Core 1.3.8), nicht dem Administrator, der einspielt: es
    sieht nur die Module, die die Vorlagen brauchen (`needs`), und meldet sich nie im Browser an. Wer es abschaltet
    (Einstellungen → Konten), widerruft damit alle Schluessel der Programme.
    """
    from core.backend.accounts import service_accounts

    def issue_key(name: str) -> str:
        account = service_accounts.ensure(SERVICE_LABEL, created_by=request.user)
        if template is not None:
            service_accounts.grant_module_access(account, template.needs)
        secret = new_secret()
        ApiKey.objects.create(user=account, name=name[:100], scope=ApiKey.WRITE, kind=ApiKey.KEY,
                              prefix=secret[:10], key_hash=digest(secret))
        return secret

    return Context(base_url=public_url(request), issue_key=issue_key, user=request.user)


@router.get("")
def get_overview(request):
    require_admin(request)
    return overview()


@router.post("/installed")
def install(request, body: dict = Body(...)):
    require_admin(request)
    # Hinzufuegen stellt einen Schluessel aus und abonniert Ereignisse - wie Schluessel und Webhooks
    # nur frisch angemeldet (Sicherheits-Review w3 vom 21.10.2026, F5).
    require_recent_login(request)
    prov = provider(str(body.get("provider") or ""))
    template = next((t for t in read_templates(prov) if t.id == body.get("template")), None)
    if template is None:
        raise HttpError(404, tr("Diese Vorlage gibt es nicht."))
    if missing(template):
        raise HttpError(409, tr("Die Vorlage braucht {value}.", value=', '.join(missing(template))))
    if Automation.objects.filter(provider=prov.name, template=template.id).exists():
        raise HttpError(409, tr("Diese Vorlage ist schon eingespielt."))
    if not _ready(prov):
        raise HttpError(409, tr("Das Programm ist noch nicht verbunden (Einstellungen)."))

    try:
        result = prov.install(template, context(request, template))
    except ProviderError as error:
        raise provider_error(error) from error

    webhook_id = ""
    # Ohne Adresse hoert die Vorlage selbst (eine eigene Regel, `Provider.extra["rules"]`) - kein Abonnement.
    if template.events and result.webhook_url:
        try:
            hook = events.subscribe(result.webhook_url, template.events, label=f"{prov.name}: {template.name.removeprefix('WebSuite: ')}",
                                    module=prov.module, created_by=request.user)
            if not result.active:
                events.set_enabled(hook, False)
            webhook_id = str(hook.pk)
        except Exception as error:
            _remove_quietly(prov, result.remote_id)
            raise HttpError(400, tr("Das Abonnement liess sich nicht anlegen: {error}", error=error)) from error

    Automation.objects.create(template=template.id, provider=prov.name, version=template.version,
                              remote_id=result.remote_id, webhook_id=webhook_id, checksum=result.checksum,
                              active=result.active, problem=result.problem[:500], created_by=request.user)
    return overview()


def _remove_quietly(prov: Provider, remote_id: str) -> None:
    try:
        prov.remove(remote_id)
    except ProviderError:
        log.warning("Workflow %s in %s blieb nach einem Fehler stehen", remote_id, prov.name)


def find(automation_id: int) -> Automation:
    automation = Automation.objects.filter(pk=automation_id).first()
    if automation is None:
        raise HttpError(404, tr("Diese Automation gibt es nicht."))
    return automation


@router.put("/installed/{automation_id}")
def set_active(request, automation_id: int, body: dict = Body(...)):
    require_admin(request)
    automation = find(automation_id)
    active = bool(body.get("active"))
    if active:  # ausschalten geht immer
        require_recent_login(request)
    try:
        provider(automation.provider).set_active(automation.remote_id, active)
    except ProviderError as error:
        if active:
            automation.problem = str(error)[:500]
            automation.save(update_fields=["problem"])
        raise provider_error(error) from error
    hook = Webhook.objects.filter(pk=automation.webhook_id).first() if automation.webhook_id else None
    if hook is not None:
        events.set_enabled(hook, active)
    automation.active = active
    if active:
        automation.problem = ""
    automation.save(update_fields=["active", "problem"])
    return overview()


@router.delete("/installed/{automation_id}")
def remove(request, automation_id: int, keep_remote: bool = False):
    """Entfernen. `keep_remote` laesst den Workflow im Programm stehen (etwa wenn es weg ist)."""
    require_admin(request)
    automation = find(automation_id)
    if not keep_remote:
        try:
            provider(automation.provider).remove(automation.remote_id)
        except ProviderError as error:
            raise provider_error(error) from error
    if automation.webhook_id:
        events.unsubscribe(automation.webhook_id)
    automation.delete()
    return overview()


@router.post("/installed/{automation_id}/update")
def update(request, automation_id: int):
    require_admin(request)
    require_recent_login(request)
    automation = find(automation_id)
    prov = provider(automation.provider)
    template = next((t for t in read_templates(prov) if t.id == automation.template), None)
    if template is None:
        raise HttpError(404, tr("Die Vorlage gibt es nicht mehr."))
    if not newer(template, automation):
        raise HttpError(409, tr("Die Automation ist schon auf dem neuesten Stand."))
    if not (prov.replace and prov.fingerprint and prov.copy):
        raise HttpError(409, tr("{name} kann Vorlagen nicht aktualisieren.", name=prov.name))
    try:
        unchanged = prov.fingerprint(automation.remote_id) == automation.checksum
        update_with = prov.replace if unchanged else prov.copy
        result = update_with(template, context(request, template), automation.remote_id)
    except ProviderError as error:
        raise provider_error(error) from error

    hook = Webhook.objects.filter(pk=automation.webhook_id).first() if automation.webhook_id else None
    if template.events and result.webhook_url:
        if hook is None:
            hook = events.subscribe(result.webhook_url, template.events, label=f"{prov.name}: {template.name.removeprefix('WebSuite: ')}",
                                    module=prov.module, created_by=request.user)
        else:
            hook.url, hook.events = events.check_url(result.webhook_url), events.clean_events(template.events)
            hook.module = prov.module  # gehört der Erweiterung - aus, wenn sie aus ist
            hook.save(update_fields=["url", "events", "module"])
        events.set_enabled(hook, result.active)
    elif hook is not None:
        hook.delete()
        hook = None

    automation.remote_id, automation.version, automation.checksum = result.remote_id, template.version, result.checksum
    automation.active, automation.problem = result.active, result.problem[:500]
    automation.webhook_id = str(hook.pk) if hook else ""
    automation.save()
    return {**overview(), "mode": "replaced" if unchanged else "copied"}


def _runs(automation: Automation, limit: int) -> dict:
    prov = next((p for p in providers() if p.name == automation.provider), None)
    if prov is None or prov.runs is None:
        return {"runs": [], "error": ""}
    try:
        return {"runs": prov.runs(automation.remote_id, limit), "error": ""}
    except ProviderError as error:
        return {"runs": [], "error": str(error)}


@router.get("/runs")
def last_runs(request):
    """Der letzte Lauf jeder Automation - fuer die Punkte in der Liste, nachgeladen."""
    require_admin(request)
    out = {}
    for automation in Automation.objects.all():
        found = _runs(automation, 1)
        out[str(automation.pk)] = {"run": found["runs"][0] if found["runs"] else None, "error": found["error"]}
    return out


@router.get("/installed/{automation_id}/runs")
def automation_runs(request, automation_id: int, limit: int = 10):
    require_admin(request)
    return _runs(find(automation_id), max(1, min(limit, 50)))


# --- Im Programm selbst angelegt ----------------------------------------------------------


def external_info(item: External, prov: Provider) -> dict:
    return {"id": item.id, "provider": prov.name, "name": item.name, "kind": item.kind, "enabled": item.enabled,
            "switchable": item.switchable, "subject": item.subject, "app": item.app, "url": item.url,
            "detail": item.detail, "last_run_at": item.last_run_at, "last_error": item.last_error}


@router.get("/external")
def list_external(request):
    """Was in den Programmen selbst laeuft - je Programm, mit Fehler statt Liste, wenn es nicht antwortet."""
    require_admin(request)
    out = []
    for prov in providers():
        if prov.external is None:
            continue
        items, error = [], ""
        try:
            if _ready(prov):
                items = [external_info(item, prov) for item in prov.external()]
            else:
                error = tr("Das Programm ist noch nicht verbunden (Einstellungen).")
        except ProviderError as error_:
            error = str(error_)
        out.append({"provider": prov.name, "label": prov.label, "items": items, "error": error})
    return {"providers": out}


@router.put("/external/{provider_name}/{path:item_id}")
def set_external(request, provider_name: str, item_id: str, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    prov = provider(provider_name)
    if prov.set_external_enabled is None:
        raise HttpError(409, tr("{name} schaltet dort nichts.", name=prov.name))
    try:
        prov.set_external_enabled(item_id, bool(body.get("enabled")))
    except ProviderError as error:
        raise provider_error(error) from error
    return list_external(request)
