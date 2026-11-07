"""
Die Form, in der ein Modul eine Tabelle beschreibt.

Diese Dataclass stand in der Fach-App und war dort schon fast das Richtige: sie
beschreibt eine Tabelle vollstaendig, ohne etwas ueber ihren Inhalt zu wissen.
Ihr fehlte die Registry - und zwei Felder, ohne die der generische Layer
Fachwissen tragen musste (siehe `column_source` und `upsert_on`).
"""

from dataclasses import dataclass, field

#: Nur lesbare Spalten, die jede Sicherung mitbringt: die Kennung (fuer Verweise), der Urheber
#: (bei Konten ohne Adminrecht ohnehin das importierende Konto) und die Zeiten.
RESTORED_ALWAYS = ("id", "user_id", "created_at", "updated_at")

#: Die Spalten einer Tabelle je Unternehmen (`Table.company_scoped`, Core 1.3.5).
COMPANY_COLUMNS = ("company_id", "company_name")

#: Die Spalten einer teilbaren Tabelle (`Table.sharable`, Core 1.3.8): was das Konto an der Zeile darf
#: (`owner`, `write`, `read`) und wem sie gehoert.
SHARE_COLUMNS = ("share_level", "owner_name")


@dataclass(frozen=True)
class Table:
    model: type
    #: Columns the client may read, write and filter on.
    columns: tuple
    #: Columns it may never set - the server owns them.
    readonly: tuple = ("id", "user_id", "created_at")
    #: Rows this name always restricts to, e.g. audio vs video recordings.
    fixed: dict = field(default_factory=dict)

    #: Besitz ueber eine Relation statt ueber ein eigenes `user`-Feld.
    #: Ein Lookup-Pfad wie `"section__script"`.
    owned_via: str | None = None

    #: Spalte auf der Leitung -> Attributpfad am Modell, wenn die Namen
    #: auseinandergehen: `{"storage_path": "file.name"}`.
    #:
    #: Vorher stand genau dieser eine Fall als `isinstance(row, Recording)`
    #: mitten im generischen Layer - die Plattform kannte ein Modell ihres
    #: Moduls. Solche Spalten sind abgeleitet und deshalb nie schreibbar.
    column_source: dict = field(default_factory=dict)

    #: Spalte, ueber die eine **vorhandene** Zeile gesucht wird, statt eine
    #: zweite anzulegen.
    #:
    #: Der Fall ist der zweistufige Upload: der Browser schickt erst die Datei
    #: (die eine Zeile anlegt) und danach deren Metadaten. Ohne das wuerde der
    #: zweite Schritt eine zweite Aufnahme aus einer Datei machen, die schon
    #: eine hat.
    upsert_on: str | None = None

    #: Wem die Zeilen gehoeren. `"owner"`: jede Zeile einem Konto, und jedes
    #: Konto sieht nur seine - so ist es bei den Skripten. `"shared"`: alle
    #: angemeldeten Konten sehen und bearbeiten alle Zeilen, wie im CRM, wo ein
    #: Team dieselben Leads anruft. `user` bleibt dann stehen und heisst
    #: „angelegt von"; er wird gesetzt, aber nicht gefiltert.
    scope: str = "owner"

    #: Nur lesen: Anlegen, Aendern und Loeschen enden mit 405. Fuer Tabellen,
    #: die andere Stellen pflegen - etwa die Konten, die der Admin anlegt.
    read_only: bool = False

    #: Spalten, die `q=` durchsucht (Teilstring, ohne Gross/Klein, ODER-verknuepft).
    search: tuple = ()
    #: JSON-Spalten, in die Filter und Sortierung hineingreifen duerfen:
    #: `data.<Feld>=eq.x`, `order=data.<Feld>.desc`. `q=` durchsucht sie als Text.
    #: Fuer Spiegel fremder Tabellen, deren Felder erst zur Laufzeit feststehen.
    json_filter: tuple = ()

    #: Rechte in Modulen (`registry/rights.py`) - Administratoren haben alle.
    #: `read_right`: ohne dieses Recht liest niemand die Tabelle (403).
    read_right: str | None = None
    #: Spalte -> Recht: ohne das Recht kommt die Spalte leer zurueck und laesst sich weder
    #: filtern noch sortieren (etwa Besucherzahlen an einer Webseite).
    read_rights: dict = field(default_factory=dict)
    #: Spalte -> Recht: ohne das Recht laesst sie sich nicht setzen (403).
    write_rights: dict = field(default_factory=dict)

    #: Nur lesbare Spalten (`readonly`), die eine Sicherung trotzdem setzt, weil der Beitrag des
    #: Moduls sie selbst prueft (Nummern, Kennungen, Zeitpunkte). Alle anderen nur lesbaren Spalten
    #: ausser `RESTORED_ALWAYS` verwirft das Einspielen bei Konten ohne Adminrecht
    #: (`platform/backup.restorable`) - was `/api/db` nicht setzen laesst, setzt auch keine Datei.
    restore_checked: tuple = ()

    #: Zusatzfelder erlaubt (Core 1.3.4, `database/custom_fields.py`): ein Admin legt unter
    #: Einstellungen → Zusatzfelder eigene Felder an; sie kommen in `/api/db` als Spalten `x_…`
    #: mit, lassen sich filtern, sortieren und schreiben - ohne Migration im Modul. Nur fuer
    #: Tabellen mit UUID-Schluessel.
    customizable: bool = False
    #: Name der Tabelle fuer Menschen - ein Schluessel fuer `t()` (`crm.organizations.title`).
    label: str = ""
    #: Spalten, die einen Datensatz benennen - fuer Verweise aus Zusatzfeldern (`("name",)`).
    label_columns: tuple = ()
    #: Die Seite einer Zeile in der App, mit `{id}` fuer ihre Kennung (`"/crm/organisation/{id}"`) -
    #: daraus macht ein Verweis-Zusatzfeld einen Link. Der Core kennt die Routen der Module nicht;
    #: das Modul meldet sie hier mit. Leer: der Verweis bleibt Text.
    row_href: str = ""
    #: Eingebaute Spalten, die Regeln ohne Code lesen duerfen (Core 1.3.4, Stufe 3): „Pflicht wenn
    #: Status = erledigt“. Spalte -> Schluessel fuer `t()` (`"tickets.field.status"`) oder
    #: `{"label": …, "choices": {wert: schluessel}}`. Die Art folgt dem Modellfeld. Nur Spalten, die
    #: jedes Konto lesen darf (nicht in `read_rights`) - eine Regel ist kein Weg, Verstecktes zu erraten.
    rule_columns: dict = field(default_factory=dict)
    #: Wer die Tabelle ueberhaupt erreicht - `access(user) -> "write" | "read" | None`. Fuer die
    #: eigenen Tabellen (Core 1.3.4, `custom_tables.py`), deren Gruppen ein Admin je Tabelle setzt.
    #: `None` heisst: fuer dieses Konto gibt es die Tabelle nicht (404), `"read"`: nur lesen (403
    #: beim Schreiben). Ohne `access` gilt, was die Tuer der Module sagt (`module_gate.py`).
    access: object = None
    #: Nach dem Schreiben der Zusatzfelder einer Zeile (samt Regeln) - `on_values(row)`, auf jedem Weg,
    #: der `custom_fields.write`/`finish` nimmt. Die eigenen Tabellen fuehren damit den Titel nach.
    on_values: object = None
    #: Je Unternehmen (Core 1.3.5, `database/companies.py`): das Modell erbt `CompanyOwned`, und
    #: `/api/db`, MCP, Sicherung, Zusatzfelder und Rueckverweise sehen nur Zeilen der Unternehmen, die
    #: das Konto gerade sieht. Die Spalten `company_id` (beim Anlegen waehlbar, geprueft) und
    #: `company_name` (abgeleitet) kommen von selbst dazu. Ohne eigenes Feld `company`, aber mit
    #: `company_filter` (Stufe 3): die Tabelle folgt ihrem Elternteil (`ticket__company_id__in`) und
    #: bekommt keine eigenen Spalten.
    company_scoped: bool = False
    #: Wie eine Tabelle je Unternehmen eingrenzt, wenn nicht schlicht nach `company` (Core 1.3.5, Stufe 2):
    #: `company_filter(queryset, ids) -> queryset` mit den Unternehmen `ids`, die das Konto gerade sieht
    #: (Sicherung: alle seine). Fuer Daten, die ein Modul je nach Einstellung gemeinsam fuehrt - etwa die
    #: Kundenkartei des CRM, die alle Unternehmen teilen koennen. Gilt auf jedem Weg wie `company_scoped`.
    company_filter: object = None
    #: Spalten, deren Wert das Modul je Anfrage ausrechnet (Core 1.3.5, Stufe 2) - etwa der Status einer
    #: Organisation im gewaehlten Unternehmen. `compute(user) -> {spalte: Ausdruck}` liefert je Spalte
    #: einen Django-Ausdruck; `/api/db` liest, filtert und sortiert danach. Schreiben geht wie sonst ans
    #: Modell - wer es umleiten muss, nimmt `on_update`. Eine berechnete Spalte, die kein Feld ist, gehoert
    #: in `readonly`.
    computed: tuple = ()
    compute: object = None
    #: Bevor `/api/db` (PATCH) Werte an eine vorhandene Zeile gibt: `on_update(row, values, user) -> values`.
    #: Das Modul nimmt heraus, was es selbst schreibt (etwa den Status je Unternehmen), und gibt den Rest
    #: zurueck. Ohne: alles geht an die Zeile.
    on_update: object = None
    #: Teilen mit Gruppen (Core 1.3.8, `database/sharing.py`): der Besitzer gibt eine Zeile fuer Gruppen
    #: frei (lesen oder bearbeiten, `core.Share`). Mitglieder sehen sie in `/api/db`, mit `write`
    #: aendern sie sie; loeschen und teilen nur der Besitzer. Die Spalten `share_level` und
    #: `owner_name` kommen von selbst dazu. Nur fuer Tabellen mit Besitzer (`Owned`) und UUID.
    sharable: bool = False
    #: Eine Tabelle, die an einer teilbaren haengt - der Lookup-Pfad zu ihr (`"script"` bei den
    #: Abschnitten eines Skripts). Ihre Zeilen sieht, wer die Elternzeile sieht, und aendert, wer sie
    #: bearbeiten darf; was ein Mitglied darin anlegt, gehoert dem Besitzer der Elternzeile.
    shared_with: str | None = None
    #: Verlauf je Feld (Core 1.3.8, `database/history.py`): jede Aenderung an einer Spalte (und an den
    #: Zusatzfeldern) wird festgehalten - wer, wann, auf welchem Weg, alt -> neu. Nicht erfasst: was der
    #: Server setzt (`readonly`), abgeleitete und berechnete Spalten, Namen wie Passwort/Token/Geheimnis
    #: und `history_exclude`. Das Modell braucht `TrackedQuerySet` (oder `Trashable`), damit auch
    #: `QuerySet.update` erfasst wird.
    history: bool = False
    #: Spalten, die nie in den Verlauf kommen - etwa Felder, die das Modul als geheim fuehrt.
    history_exclude: tuple = ()
    #: Papierkorb (Core 1.3.8, `database/trash.py`): Loeschen legt die Zeile in den Papierkorb
    #: (`deleted_at`), jede Abfrage ueber `Model.objects` sieht sie nicht mehr; endgueltig nach der Frist
    #: (Einstellungen → Daten → Papierkorb). Das Modell erbt `Trashable`.
    trash: bool = False

    def __post_init__(self):
        if self.computed and (self.compute is None
                              or any(c not in self.columns or c in self.column_source for c in self.computed)):
            raise ValueError(f"{self.model.__name__}: computed braucht compute und nennt nur eigene Spalten "
                             "(ohne column_source).")
        if self.company_scoped:
            field = next((f for f in self.model._meta.get_fields() if f.name == "company"), None)
            owns = field is not None and getattr(field, "many_to_one", False) \
                and field.related_model._meta.label == "core.Company"
            if not owns and self.company_filter is None:
                raise ValueError(f"{self.model.__name__}: company_scoped braucht das Feld company (CompanyOwned) "
                                 "oder einen company_filter.")
            if owns:
                # Frozen: die abgeleiteten Felder einmal hier, nicht bei jedem Lesen.
                columns = tuple(self.columns) + tuple(c for c in COMPANY_COLUMNS if c not in self.columns)
                object.__setattr__(self, "columns", columns)
                object.__setattr__(self, "column_source", {**self.column_source, "company_name": "company.name"})
                object.__setattr__(self, "readonly", tuple(c for c in self.readonly if c != "company_id"))
            # Sonst (Stufe 3): eine Tabelle, die ihrem Elternteil folgt (der Verlauf eines Tickets, die
            # Aufgaben eines Projekts) - sie grenzt ueber `company_filter` ein und hat keine eigenen Spalten.
        if self.sharable or self.shared_with:
            from django.db.models import UUIDField

            if self.sharable and self.shared_with:
                raise ValueError(f"{self.model.__name__}: sharable oder shared_with, nicht beides.")
            if self.scope != "owner" or self.owned_via or not hasattr(self.model, "user"):
                raise ValueError(f"{self.model.__name__}: Teilen gibt es nur fuer Tabellen mit Besitzer (Owned).")
            if self.sharable:
                if not isinstance(self.model._meta.pk, UUIDField):
                    raise ValueError(f"{self.model.__name__}: Teilen braucht einen UUID-Schluessel.")
                columns = tuple(self.columns) + tuple(c for c in SHARE_COLUMNS if c not in self.columns)
                object.__setattr__(self, "columns", columns)
                object.__setattr__(self, "column_source", {**self.column_source, "owner_name": "user.username"})
                object.__setattr__(self, "readonly", tuple(self.readonly) + ("share_level",))
        if self.trash:
            from core.backend.database.trash import Trashable

            if not issubclass(self.model, Trashable):
                raise ValueError(f"{self.model.__name__}: trash braucht ein Modell, das Trashable erbt.")
        if self.history:
            from core.backend.database.history import TrackedQuerySet, watch

            if not issubclass(getattr(self.model._default_manager, "_queryset_class", object), TrackedQuerySet):
                raise ValueError(f"{self.model.__name__}: history braucht TrackedQuerySet als Manager "
                                 "(oder Trashable) - sonst fehlte QuerySet.update im Verlauf.")
            watch(self.model)
        if self.scope not in ("owner", "shared"):
            raise ValueError(f"Unbekannter scope {self.scope!r} - erlaubt sind 'owner' und 'shared'.")
        if self.customizable:
            from django.db.models import UUIDField

            if not isinstance(self.model._meta.pk, UUIDField):
                raise ValueError(f"{self.model.__name__}: Zusatzfelder brauchen einen UUID-Schluessel.")
            if any(column.startswith("x_") for column in self.columns):
                raise ValueError(f"{self.model.__name__}: Spalten mit 'x_' gehoeren den Zusatzfeldern.")
        for column in self.rule_columns:
            if not self.customizable or column not in self.columns or column in self.read_rights \
                    or column.startswith("x_") or column in self.column_source:
                raise ValueError(f"{self.model.__name__}: rule_columns nennt {column!r} - nur lesbare Spalten "
                                 "einer anpassbaren Tabelle, ohne read_rights.")
        if self.row_href and (not self.row_href.startswith("/") or self.row_href.startswith("//")
                              or "{id}" not in self.row_href or "\\" in self.row_href):
            raise ValueError(f"{self.model.__name__}: row_href ist ein Pfad der App mit {{id}} - etwa '/crm/organisation/{{id}}'.")

    @property
    def annotated(self) -> tuple:
        """Spalten, deren Wert eine Annotation von `base_queryset` ist (`computed`, `share_level`)."""
        return tuple(self.computed) + (("share_level",) if self.sharable else ())

    @property
    def shared(self) -> bool:
        return self.scope == "shared"

    def writable(self):
        """Was der Client setzen darf - ohne die abgeleiteten Spalten."""
        return tuple(
            column
            for column in self.columns
            if column not in self.readonly and column not in self.column_source
        )


    @property
    def owns_company(self) -> bool:
        """Traegt die Tabelle selbst ein Unternehmen (`company_id`), statt ihrem Elternteil zu folgen?"""
        return self.company_scoped and "company_id" in self.columns

    def limit_companies(self, queryset, ids):
        """Die Zeilen der Unternehmen `ids` - nach `company_filter`, sonst nach `company`."""
        if self.company_filter is not None:
            return self.company_filter(queryset, [str(i) for i in ids])
        return queryset.filter(company_id__in=ids)

    def not_restored(self) -> frozenset:
        """Was ein Konto ohne Adminrecht aus einer Sicherung nicht einspielt (siehe `restore_checked`)."""
        return frozenset(self.readonly) - set(RESTORED_ALWAYS) - set(self.restore_checked)


def computed_alias(column: str) -> str:
    """Der Name der Annotation einer berechneten Spalte (`Table.computed`) - nie der eines Felds."""
    return f"_computed_{column}"


def related_paths(table) -> list[str]:
    """
    Die Fremdschluessel hinter `column_source` (`organization.name` -> `organization`,
    `contact.organization.name` -> `contact__organization`) - fuer `select_related`. Was kein
    Fremdschluessel ist (JSON, Eigenschaften), bleibt aussen vor.

    Laedt dasselbe wie `resolve` am einzelnen Objekt (beide gehen ueber den Basis-Manager des
    verknuepften Modells), nur in einer Abfrage statt einer je Zeile (Leistungstest, Core 1.3.8).
    """
    out = set()
    for source in (getattr(table, "column_source", None) or {}).values():
        model, path = table.model, []
        for part in str(source).split(".")[:-1]:
            try:
                field = model._meta.get_field(part)
            except Exception:  # noqa: BLE001 - kein Feld, etwa eine Eigenschaft
                break
            if not (field.is_relation and (field.many_to_one or field.one_to_one)) or field.related_model is None:
                break
            path.append(part)
            model = field.related_model
        if path:
            out.add("__".join(path))
    return sorted(out)


def resolve(row, path: str):
    """`"file.name"` am Modell entlanghangeln. `None`, sobald es ins Leere geht."""
    value = row
    for part in path.split("."):
        value = getattr(value, part, None)
        if value is None:
            return None
    return value
