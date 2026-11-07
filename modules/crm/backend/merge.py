"""
Dubletten zusammenfuehren (CRM 0.8) - eine oder mehrere Organisationen gehen in einer auf.

    preview(target, sources, user)          was uebernommen wird und was mitzieht
    merge(target, sources, choices, user)   in einer Transaktion

**Felder** waehlt der Mensch je Feld (`choices = {feld: organisation}`); ohne Wahl gilt der Wert des
Ziels, ist er leer, der erste einer Quelle. Notizen werden aneinandergehaengt (`"both"`), der Status
nimmt ohne Wahl den am weitesten gekommenen (`rollup.score`), „zuletzt kontaktiert“ den juengsten.
Zusatzfelder (`x_…`) ebenso je Feld. Merkmale anderer Module (`attributes`) und die NocoDB-Zeilen
(`external_data.rows`) werden vereinigt - das Ziel gewinnt je Schluessel.

**Was mitzieht.** Jede Zeile **jedes** Moduls, die auf eine Quelle zeigt, zeigt danach auf das Ziel.
Das CRM kennt die anderen Module dafuer nicht: es fragt Djangos App-Liste nach allen Fremdschluesseln
auf `crm.Organization` (Tickets, Projekte, Leistungen, Kampagnen-Herkunft, Gespraeche, ERPNext …) und
schreibt sie um - ohne Import aus fremdem `backend/`. Kennungen als Text (Kunden-Portal) schreiben die
Module selbst um: `public.organization_merged` (`source_id`, `target_id`, `user`), in der Transaktion.

**Wer darf das (`plan`).** Vorschau und Lauf pruefen dasselbe: fuer jede Art von Zeilen, die mitzieht,
das Modul (an und fuer die Gruppen frei), die Rechte der Tabelle (`check_access`,
`missing_write_rights`) und dass das Konto jede dieser Zeilen sieht und aendern darf (`base_queryset`);
dazu, dass keine Zeile und kein Stand eines Unternehmens mitzieht, zu dem das Konto nicht gehoert
(gemeinsame Kartei). Sonst kein Zusammenfuehren (`blocked`). Die Vorschau zaehlt nur, was das Konto sieht.

**Nichts geht still verloren.** Ein Eins-zu-eins-Verweis (ein Nextcloud-Ordner, die Verknuepfung mit
ERPNext, ein Umami-Weg), den das Ziel schon hat, bleibt beim Ziel; der der Quelle ginge mit ihr - das
nennt die Vorschau (`dropped`), und der Lauf verlangt dafuer eine eigene Bestaetigung (`confirm_loss`).
Haben Beteiligte **Zugaenge im Kunden-Portal**, sehen deren Kunden danach alles der zusammengefuehrten
Organisation - auch dafuer eine eigene Bestaetigung (`confirm_portal`). Was Module ausser
Fremdschluesseln betrifft, melden sie ueber `public.organization_merge_check`.

**Kontakte** behalten ihre Kennung (`O12M3`), gehoeren aber dem Unternehmen des Ziels; die Chronik
bleibt in ihrem Unternehmen. Alte Lead-Kennungen (`LeadAlias`) zeigen danach aufs Ziel. Der Stand eines anderen Unternehmens (gemeinsame Kundenkartei)
zieht als `OrganizationState` mit, wenn das Ziel dort noch keinen hat. Bei **getrennter** Kartei nur
innerhalb eines Unternehmens.

**Danach:** die Quelle ist geloescht, ihre Kennung steht in `OrganizationAlias` (alte Links fuehren
zum Ziel, `public.resolve_organization`), in der Chronik des Ziels steht „Zusammengeführt“, im
Ereignisspeicher `crm.organization.merged`. Rueckgaengig gibt es nicht - darum Bestaetigung, **immer**
frische Anmeldung und kein Schluessel (`/api/crm/merge` ist `session_only`). Die Beteiligten werden zu
Beginn gesperrt (`select_for_update`); ist eine inzwischen in einer anderen aufgegangen: `MergeConflict`
(409). Pflichtfelder und Pruefregeln der Zusatzfelder gelten fuer das Ziel danach wie in `/api/db`.
"""

from __future__ import annotations

from django.apps import apps
from django.db import IntegrityError, models, transaction

from core.backend.database import custom_fields
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from . import rollup, states
from .models import Activity, Contact, DuplicateDismissal, Organization, OrganizationAlias, OrganizationState

MAX_SOURCES = 10


class MergeConflict(DataRuleError):
    """Eine der Organisationen gibt es nicht mehr (inzwischen zusammengefuehrt oder geloescht) - 409."""

#: Felder mit Wahl je Feld. `phone` steht fuer alle vier Teile der Nummer.
TEXT_FIELDS = ("name", "kind", "industry", "street", "postal_code", "city", "country", "website", "email")
PHONE = ("phone_country", "phone_area", "phone_number", "phone_extension")
STATE_FIELDS = ("status", "source", "assigned_to_id", "contact_id")
FIELDS = (*TEXT_FIELDS, "phone", "notes", *STATE_FIELDS)
#: Was die Organisation selbst verwaltet - nie ueber den Weg der Fremdschluessel.
OWN = (OrganizationState, DuplicateDismissal)


def _value(org: Organization, field: str):
    if field == "phone":
        return org.phone_display
    if field == "contact_id":
        return (org.contact.name or org.contact.email or org.contact.display_id) if org.contact_id else ""
    value = getattr(org, field)
    return "" if value is None else value


def references():
    """Alle Fremdschluessel aller installierten Apps auf `crm.Organization` - ausser denen des CRM selbst."""
    found = []
    for model in apps.get_models():
        if model in OWN or model is Organization:
            continue
        for field in model._meta.get_fields():
            if isinstance(field, models.ForeignKey) and field.related_model is Organization and field.concrete:
                found.append((model, field))
    return found


def _label(model) -> str:
    return f"{model._meta.app_label}.{model._meta.model_name}"


def links():
    """Alles, was mitzieht: Kontakte, Chronik des CRM und die Fremdschluessel aller anderen Apps."""
    own = [(Contact, Contact._meta.get_field("organization")), (Activity, Activity._meta.get_field("organization"))]
    return own + [r for r in references() if r[0] not in (Contact, Activity)]


def _module_of(model) -> str:
    """Das Modul (oder die Erweiterung) eines Modells - `modules.crm.extensions.nextcloud.backend` -> `crm.nextcloud`."""
    from core.backend.registry import TABLE_OWNERS, all_tables

    for name, table in all_tables().items():
        if table.model is model and TABLE_OWNERS.get(name):
            return TABLE_OWNERS[name]
    parts = apps.get_app_config(model._meta.app_label).name.split(".")
    if parts[0] == "modules" and len(parts) > 3 and parts[2] == "extensions":
        return f"{parts[1]}.{parts[3]}"
    if parts[0] == "modules" and len(parts) > 1:
        return parts[1]
    return "core"


def _tables_of(model) -> list:
    from core.backend.registry import all_tables

    return [table for table in all_tables().values() if table.model is model and not table.read_only]


def _why_not(model, field, rows, user, mine: set) -> str:
    """Warum dieses Konto diese Zeilen nicht mitziehen darf - leer, wenn es darf."""
    from ninja.errors import HttpError

    from core.backend.database.db_api import base_queryset, check_access, missing_write_rights
    from core.backend.platform.module_gate import module_usable
    from core.backend.registry.state import is_enabled

    module = _module_of(model)
    if module != "core" and is_enabled(module) and not module_usable(user, module):
        return "module"
    if any(f.name == "company" for f in model._meta.get_fields()) and rows.exclude(company_id__isnull=True).exclude(
            company_id__in=mine).exists():
        return "company"
    tables = _tables_of(model)
    if not tables or not is_enabled(module):
        # Eine Verknuepfung ohne eigene Tabelle (Ordner, ERPNext, Umami) oder ein Modul, das aus ist:
        # die Zeilen ziehen mit, sonst gingen sie mit der Quelle verloren.
        return ""
    table = tables[0]
    try:
        check_access(table, user, write=True)
    except HttpError:
        return "rights"
    if missing_write_rights(table, user, {field.attname: None}):
        return "rights"
    if base_queryset(table, user, write=True).filter(pk__in=rows.values("pk")).count() != rows.count():
        return "hidden"
    return ""


def plan(target: Organization, sources: list[Organization], user) -> dict:
    """
    Was mitzieht, was verloren ginge, was das Konto nicht darf - fuer Vorschau und Lauf gleich.
    `others`/`moving` zaehlen nur, was das Konto sieht; `blocked` nennt die Art ohne Zahl.
    """
    from core.backend.database import companies

    from .events import organization_merge_check

    source_ids = [s.pk for s in sources]
    moving = {"contacts": 0, "activities": 0}
    own_key = {Contact: "contacts", Activity: "activities"}
    others, dropped, blocked, portal = [], [], [], []
    with companies.selecting(companies.ALL):
        mine = set(companies.member_ids(user))
        # Der Stand anderer Unternehmen zieht mit - und der eigene einer Quelle aus einem anderen.
        foreign_state = OrganizationState.objects.filter(organization_id__in=source_ids).exclude(
            company_id__in=mine).exists() or any(
            s.company_id and str(s.company_id) not in mine for s in sources)
        if foreign_state:
            blocked.append({"kind": "crm.organizationstate", "label": str(OrganizationState._meta.verbose_name_plural),
                            "reason": "company"})
        for model, field in links():
            rows = model.objects.filter(**{f"{field.name}__in": source_ids})
            count = rows.count()
            if not count:
                continue
            entry = {"kind": _label(model), "label": str(model._meta.verbose_name_plural), "count": count}
            reason = _why_not(model, field, rows, user, mine)
            if reason:
                blocked.append({"kind": entry["kind"], "label": entry["label"], "reason": reason})
                continue
            if model in own_key:
                moving[own_key[model]] = count
                continue
            if (field.one_to_one or field.unique) and model.objects.filter(**{field.name: target}).exists():
                dropped.append(entry)
                continue
            others.append(entry)
    for _, answer in organization_merge_check.send(sender=Organization, source_ids=[str(i) for i in source_ids],
                                                   target_id=str(target.pk), user=user):
        for entry in answer or []:
            row = {"kind": str(entry.get("kind", "")), "label": str(entry.get("label", "")),
                   "count": int(entry.get("count") or 0)}
            if entry.get("blocked"):
                blocked.append({"kind": row["kind"], "label": row["label"], "reason": str(entry["blocked"])})
            elif entry.get("dropped"):
                dropped.append(row)
            elif entry.get("portal"):
                portal.append(row)
            elif row["count"]:
                others.append(row)
    total = sum(moving.values()) + sum(e["count"] for e in others)
    return {"moving": moving, "others": others, "dropped": dropped, "blocked": blocked, "portal": portal,
            "total": total}


def blocked_message(blocked: list[dict]) -> str:
    return tr("Zusammenführen geht nicht - dir fehlen Rechte an: {what}.",
              what=", ".join(dict.fromkeys(e["label"] for e in blocked)))


def _check(target: Organization, sources: list[Organization]) -> None:
    if not sources:
        raise DataRuleError(tr("Mindestens eine zweite Organisation wählen."))
    if len(sources) > MAX_SOURCES:
        raise DataRuleError(tr("Höchstens {max} Organisationen auf einmal.", max=MAX_SOURCES))
    if any(s.pk == target.pk for s in sources):
        raise DataRuleError(tr("Eine Organisation lässt sich nicht mit sich selbst zusammenführen."))
    if not states.shared() and any(s.company_id != target.company_id for s in sources):
        raise DataRuleError(tr("Bei getrennter Kundenkartei nur Organisationen desselben Unternehmens."))


def _custom(target: Organization, sources: list[Organization]):
    fields = [f for f in custom_fields.fields_for("crm_organizations") if not custom_fields.is_computed(f)]
    values = custom_fields.values_for("crm_organizations", [target.pk, *[s.pk for s in sources]], fields)
    return fields, values


def default_choice(field: str, target: Organization, sources: list[Organization]) -> str:
    orgs = [target, *sources]
    if field == "notes":
        filled = [o for o in orgs if (o.notes or "").strip()]
        return "both" if len(filled) > 1 else str((filled or [target])[0].pk)
    if field == "status":
        same = [o for o in orgs if o.company_id == target.company_id]
        return str(max(same, key=lambda o: rollup.score(o.status)).pk)
    for org in orgs:
        if field in STATE_FIELDS and org.company_id != target.company_id:
            continue
        value = _value(org, field)
        if value not in ("", None):
            return str(org.pk)
    return str(target.pk)


def preview(target: Organization, sources: list[Organization], user) -> dict:
    """Je Feld die Werte aller Beteiligten und die Vorgabe; dazu, was mitzieht (Zahlen je Art)."""
    _check(target, sources)
    orgs = [target, *sources]
    rows = []
    for field in FIELDS:
        options = [{"organization_id": str(o.pk), "value": _value(o, field)} for o in orgs
                   if not (field in STATE_FIELDS and o.company_id != target.company_id)]
        if len({str(opt["value"]) for opt in options}) <= 1 and (
                field != "notes" or sum(1 for opt in options if str(opt["value"]).strip()) < 2):
            continue
        rows.append({"field": field, "options": options, "choice": default_choice(field, target, sources)})
    fields, values = _custom(target, sources)
    for field in fields:
        options = [{"organization_id": str(o.pk), "value": values.get(str(o.pk), {}).get(field.name)} for o in orgs]
        if len({str(opt["value"]) for opt in options if opt["value"] not in (None, "")}) <= 1:
            continue
        choice = next((opt["organization_id"] for opt in options if opt["value"] not in (None, "")), str(target.pk))
        rows.append({"field": field.name, "label": custom_fields.label_of(field), "custom": True,
                     "options": options, "choice": choice})
    found = plan(target, sources, user)
    return {
        "target": _summary(target), "sources": [_summary(s) for s in sources], "fields": rows, **found,
        # Immer: zusammenfuehren laesst sich nicht rueckgaengig machen.
        "fresh_login": True,
    }


def _summary(org: Organization) -> dict:
    return {"id": str(org.pk), "name": org.name, "display_id": org.display_id, "city": org.city,
            "status": org.status, "company_id": str(org.company_id) if org.company_id else None,
            "created_at": org.created_at.isoformat() if org.created_at else None}


def _relink(model, field, source: Organization, target: Organization) -> tuple[int, int]:
    """Alle Zeilen von `model`, die ueber `field` auf die Quelle zeigen, auf das Ziel - (umgezogen, verworfen)."""
    queryset = model.objects.filter(**{field.name: source})
    if field.one_to_one or field.unique:
        if model.objects.filter(**{field.name: target}).exists():
            return 0, queryset.count()
    try:
        with transaction.atomic():
            return queryset.update(**{field.name: target}), 0
    except IntegrityError:
        pass
    # Eine Eindeutigkeit (etwa je Organisation und Sache): Zeile fuer Zeile, was nicht geht, bleibt bei der Quelle.
    moved = dropped = 0
    for pk in list(queryset.values_list("pk", flat=True)):
        try:
            with transaction.atomic():
                model.objects.filter(pk=pk).update(**{field.name: target})
            moved += 1
        except IntegrityError:
            dropped += 1
    return moved, dropped


def _merge_dict(first: dict, second: dict) -> dict:
    out = dict(second or {})
    out.update(first or {})
    return out


def _locked(target: Organization, sources: list[Organization]) -> tuple[Organization, list[Organization]]:
    """Die Beteiligten frisch und gesperrt, immer in derselben Reihenfolge (keine Verklemmung)."""
    wanted = [target.pk, *[s.pk for s in sources]]
    found = {o.pk: o for o in Organization.objects.select_for_update().filter(pk__in=wanted).order_by("pk")}
    if len(found) != len(set(wanted)):
        raise MergeConflict(tr("Eine der Organisationen gibt es nicht mehr - sie wurde inzwischen zusammengeführt "
                               "oder gelöscht. Bitte die Liste neu laden."))
    return found[target.pk], [found[s.pk] for s in sources]


def merge(target: Organization, sources: list[Organization], choices: dict, user, *,
          confirm_loss: bool = False, confirm_portal: bool = False) -> dict:
    """
    In einer Transaktion zusammenfuehren - der Aufrufer hat Sichtbarkeit der Organisationen geprueft; was
    mitzieht, prueft `plan` hier noch einmal (wie die Vorschau).
    """
    with transaction.atomic():
        target, sources = _locked(target, sources)
        return _merge(target, sources, choices, user, confirm_loss=confirm_loss, confirm_portal=confirm_portal)


def _merge(target: Organization, sources: list[Organization], choices: dict, user, *,
           confirm_loss: bool, confirm_portal: bool) -> dict:
    from core.backend.database.actor import acting_as

    from .events import organization_merged, record_changed

    _check(target, sources)
    found = plan(target, sources, user)
    if found["blocked"]:
        raise DataRuleError(blocked_message(found["blocked"]))
    if found["portal"] and not confirm_portal:
        raise DataRuleError(tr("Zugänge im Kunden-Portal sehen danach alles der zusammengeführten Organisation - "
                               "bitte eigens bestätigen."))
    if found["dropped"] and not confirm_loss:
        raise DataRuleError(tr("Beim Zusammenführen ginge etwas verloren: {what} - bitte eigens bestätigen.",
                               what=", ".join(e["label"] for e in found["dropped"])))
    orgs = {str(o.pk): o for o in (target, *sources)}
    choices = dict(choices or {})
    fields, custom_values = _custom(target, sources)
    by_name = {f.name: f for f in fields}
    for field, choice in choices.items():
        if field not in FIELDS and field not in by_name:
            raise DataRuleError(tr("Unbekanntes Feld {field}.", field=repr(field)))
        if choice not in orgs and not (field == "notes" and choice == "both"):
            raise DataRuleError(tr("Die Wahl für {field} gehört zu keiner der Organisationen.", field=field))
        if field in STATE_FIELDS and orgs.get(choice) and orgs[choice].company_id != target.company_id:
            raise DataRuleError(tr("Der Stand eines anderen Unternehmens lässt sich nicht übernehmen."))

    report = {"moved": {}, "dropped": {}}
    with acting_as(user):
        # Die Werte vor dem Umzug lesen - danach gibt es die Quellen nicht mehr.
        picked = {field: choices.get(field) or default_choice(field, target, sources) for field in FIELDS}
        values: dict = {}
        for field in TEXT_FIELDS:
            values[field] = getattr(orgs[picked[field]], field)
        for name in PHONE:
            values[name] = getattr(orgs[picked["phone"]], name)
        if picked["notes"] == "both":
            parts = [o.notes.strip() for o in orgs.values() if (o.notes or "").strip()]
            values["notes"] = "\n\n".join(dict.fromkeys(parts))
        else:
            values["notes"] = orgs[picked["notes"]].notes
        for field in STATE_FIELDS:
            values[field] = getattr(orgs[picked[field]], field)
        contacted = [o.last_contacted_at for o in orgs.values()
                     if o.last_contacted_at and o.company_id == target.company_id]
        values["last_contacted_at"] = max(contacted) if contacted else None
        attributes, external = dict(target.attributes or {}), dict(target.external_data or {})
        rows = list(external.get("rows") or [])
        for source in sources:
            attributes = _merge_dict(attributes, source.attributes)
            rows += [row for row in (source.external_data or {}).get("rows") or [] if row not in rows]
        if rows:
            external["rows"] = rows
        custom_choice = {name: choices.get(name) for name in by_name}

        for source in sources:
            # Der Stand dieser Quelle in anderen Unternehmen - und ihr eigener, wenn sie einem anderen gehoert.
            for state in OrganizationState.objects.filter(organization=source):
                if str(state.company_id) == str(target.company_id) or OrganizationState.objects.filter(
                        organization=target, company_id=state.company_id).exists():
                    continue
                state.organization = target
                state.save()
            if source.company_id != target.company_id and not OrganizationState.objects.filter(
                    organization=target, company_id=source.company_id).exists():
                OrganizationState.objects.create(
                    organization=target, company_id=source.company_id, status=source.status, source=source.source,
                    assigned_to_id=source.assigned_to_id, last_contacted_at=source.last_contacted_at)
            DuplicateDismissal.objects.filter(models.Q(first=source) | models.Q(second=source)).delete()

            moved_contacts = list(Contact.objects.filter(organization=source).values_list("pk", flat=True))
            for model, field in links():
                moved, dropped = _relink(model, field, source, target)
                key = _label(model)
                if moved:
                    report["moved"][key] = report["moved"].get(key, 0) + moved
                if dropped:
                    report["dropped"][key] = report["dropped"].get(key, 0) + dropped
            if report["dropped"] and not confirm_loss:
                # Eine Eindeutigkeit, die die Vorschau nicht sah (je Organisation und Sache) - nicht still.
                raise DataRuleError(tr("Beim Zusammenführen ginge etwas verloren: {what} - bitte eigens bestätigen.",
                                       what=", ".join(report["dropped"])))
            Contact.objects.filter(pk__in=moved_contacts).update(company_id=target.company_id)

            # Zusatzfelder: die gewaehlten Werte; fehlt am Ziel einer, kommt der der Quelle.
            from core.backend.platform.models import CustomFieldValue

            mine = custom_values.get(str(target.pk), {})
            theirs = custom_values.get(str(source.pk), {})
            write = {}
            for name, field in by_name.items():
                wanted = custom_choice.get(name)
                if wanted == str(source.pk) or (wanted is None and mine.get(name) in (None, "")
                                                and theirs.get(name) not in (None, "")):
                    if theirs.get(name) not in (None, ""):
                        write[field] = custom_fields.clean_value(field, theirs[name], user)
                        mine[name] = theirs[name]
            custom_fields.write_values(target.pk, write)
            # Verweise anderer Zeilen (Zusatzfeld „Verweis“ auf eine Organisation) zeigen aufs Ziel.
            CustomFieldValue.objects.filter(field__kind="reference", value_text=str(source.pk)).update(
                value_text=str(target.pk))

            OrganizationAlias.objects.update_or_create(old_id=source.pk, defaults={
                "organization": target, "old_display_id": source.display_id, "old_name": source.name[:200],
                "merged_by": user if getattr(user, "is_authenticated", False) else None})
            organization_merged.send(sender=Organization, source_id=str(source.pk), target_id=str(target.pk),
                                     user=user)
            Activity.objects.create(
                user=user, organization=target, company_id=target.company_id, kind=Activity.MERGED,
                summary=f"{source.display_id} {source.name}"[:300],
                changes={"merged_from": [str(source.pk), source.display_id]})
            source_pk, source_display = source.pk, source.display_id
            # Endgueltig, nicht in den Papierkorb (Core 1.3.8): die Quelle ging im Ziel auf, ein Alias fuehrt weiter.
            source.hard_delete()
            for pk in moved_contacts:
                record_changed.send(sender=Contact, kind="contact", record_id=str(pk), deleted=False)
            from . import webhook_events

            webhook_events.emit_organization_merged(target, str(source_pk), source_display, user)

        # Danach gelten die gewaehlten Werte.
        target.refresh_from_db()
        for name, value in values.items():
            if name == "contact_id" and value and not Contact.objects.filter(pk=value, organization=target).exists():
                value = None
            setattr(target, name, value)
        target.attributes, target.external_data = attributes, external if rows else target.external_data
        target.save()
        # Regeln ohne Code (Pflicht, Pruefungen, berechnete Felder) wie in `/api/db` - scheitert eine,
        # bleibt alles, wie es war.
        custom_fields.apply_rules("crm_organizations", target, {}, creating=False)
        custom_fields.after_values("crm_organizations", target)
    report["target"] = str(target.pk)
    return report


def resolve(organization_id) -> str | None:
    """Die Organisation zu einer Kennung - auch einer, die in einer anderen aufging."""
    if Organization.objects.filter(pk=organization_id).exists():
        return str(organization_id)
    found = OrganizationAlias.objects.filter(old_id=organization_id).values_list("organization_id", flat=True).first()
    return str(found) if found else None

