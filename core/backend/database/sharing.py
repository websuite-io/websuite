"""
Teilen mit Gruppen (Core 1.3.8) - eine Zeile fuer Gruppen freigeben, lesen oder bearbeiten.

Eine Tabelle mit Besitzer (`Owned`) zeigt jedem Konto nur seine Zeilen. Ein Modul, dessen Zeilen ein
Team gemeinsam braucht (ein Skript, das fuenf Leute im Vertrieb lernen), meldet die Tabelle mit
`Table(sharable=True)` an und die Tabellen, die an ihr haengen, mit `Table(shared_with="<pfad>")`.
Der Besitzer gibt eine Zeile dann fuer Gruppen frei (`core.Share`, `platform/shares_api.py`).

Was gilt - auf jedem Weg, der bei `db_api.base_queryset` beginnt (Lesen, Aendern, Loeschen, Verweise,
Rueckverweise):

- **Sehen** darf die Zeile, wem sie gehoert oder wer in einer Gruppe mit Freigabe ist.
- **Aendern** darf sie der Besitzer und, wer in einer Gruppe mit `write` ist.
- **Loeschen** und **teilen** darf eine teilbare Zeile nur ihr Besitzer. Die Zeilen, die an ihr
  haengen (Abschnitte), loescht auch, wer bearbeiten darf - das gehoert zum Bearbeiten.
- **Was ein Mitglied an einer fremden Zeile anlegt**, gehoert deren Besitzer - sonst fehlte es in
  seiner Sicherung und blieb nach dem Ende der Freigabe als Waise beim Mitglied.
- **Alles andere bleibt je Konto:** Tabellen ohne `sharable`/`shared_with` (Lernstand, Versuche,
  Aufnahmen) duerfen auf geteilte Zeilen zeigen, sehen aber nur die eigenen.

Die Sicherung nimmt weiter nur die eigenen Zeilen (`backup.export_tables`) - eine geteilte Zeile
steht in der Sicherung ihres Besitzers.
"""

from __future__ import annotations

from django.db.models import Case, CharField, Q, Value, When


def group_names(user) -> list[str]:
    """Die Gruppen des Kontos - mit ihnen sieht es Freigaben."""
    if not getattr(user, "is_authenticated", False):
        return []
    return list(user.groups.values_list("name", flat=True))


def root_name(table) -> str | None:
    """Der Name der teilbaren Tabelle, an der `table` haengt (oder `table` selbst) - sonst `None`."""
    from core.backend import registry

    if table.sharable:
        target = table.model
    elif table.shared_with:
        target = table.model
        for part in table.shared_with.split("__"):
            target = target._meta.get_field(part).related_model
    else:
        return None
    return next((name for name, entry in registry.all_tables().items()
                 if entry.sharable and entry.model is target), None)


def shared_ids(name: str, user, *, write: bool = False):
    """Die Kennungen der Zeilen von `name`, die das Konto ueber eine Gruppe sieht (mit `write`: aendern darf)."""
    from core.backend.platform.models import Share

    shares = Share.objects.filter(table=name, group__in=group_names(user))
    if write:
        shares = shares.filter(level=Share.WRITE)
    return shares.values("row_id")


def condition(table, user, *, write: bool = False) -> Q:
    """Welche Zeilen dieser Tabelle das Konto sieht (oder mit `write` aendern darf)."""
    own = Q(user=user)
    name = root_name(table)
    if name is None:
        return own
    ids = shared_ids(name, user, write=write)
    if table.sharable:
        return own | Q(pk__in=ids)
    # Was an einer eigenen Elternzeile haengt, gehoert dem Besitzer ohnehin (`owner_for_new`); die
    # Elternzeile selbst nennt ihn trotzdem mit, falls eine aeltere Zeile noch dem Mitglied gehoert.
    path = table.shared_with
    return own | Q(**{f"{path}__user": user}) | Q(**{f"{path}__in": ids})


def share_level(user):
    """Was das Konto an einer Zeile einer teilbaren Tabelle darf - als Ausdruck fuer `annotate`."""
    def expression(name: str):
        return Case(
            When(user=user, then=Value("owner")),
            When(pk__in=shared_ids(name, user, write=True), then=Value("write")),
            default=Value("read"),
            output_field=CharField(),
        )
    return expression


def owner_for_new(table, payload: dict, user):
    """
    Wem eine neue Zeile einer angehaengten Tabelle gehoert: dem Besitzer der Elternzeile.

    `payload` hat die Elternzeile schon als `<feld>_id` (geprueft von `check_reference`). Nur fuer
    `shared_with` mit einem einfachen Pfad - ein Pfad ueber mehrere Stufen bleibt beim Schreibenden.
    """
    if not table.shared_with or "__" in table.shared_with:
        return user
    field = table.model._meta.get_field(table.shared_with)
    parent_id = payload.get(f"{table.shared_with}_id")
    if parent_id in (None, ""):
        return user
    owner_id = field.related_model.objects.filter(pk=parent_id).values_list("user_id", flat=True).first()
    if owner_id is None or owner_id == user.pk:
        return user
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(pk=owner_id)


def sharing_table(model):
    """Die Tabelle mit Teilen (`sharable` oder `shared_with`), unter der `model` angemeldet ist."""
    from core.backend import registry

    return next((t for t in registry.all_tables().values()
                 if t.model is model and (t.sharable or t.shared_with)), None)


def parent_column(table) -> str | None:
    """Die Spalte, mit der eine angehaengte Zeile an ihrer Elternzeile haengt (`script_id`)."""
    if table is None or not table.shared_with or "__" in table.shared_with:
        return None
    return f"{table.shared_with}_id"


def watch_deletes(model, name: str) -> None:
    """Geht eine teilbare Zeile, gehen ihre Freigaben mit - auf jedem Weg des Loeschens."""
    from django.db.models.signals import post_delete

    def drop(sender, instance, **kwargs):
        from core.backend.platform.models import Share

        Share.objects.filter(table=name, row_id=instance.pk).delete()

    post_delete.connect(drop, sender=model, dispatch_uid=f"core.sharing.{name}", weak=False)
