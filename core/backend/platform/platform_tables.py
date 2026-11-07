"""
Die Tabellen der Plattform - was jedes Modul lesen darf, ohne jemanden zu fragen.

Getrennt von `core/backend/database/tables.py`: dort steht die *Form* (die `Table`-Dataclass),
hier stehen die *Instanzen*. Dieselbe Trennung wie zwischen einem Typ und seinen
Werten, und sie vermeidet einen Import-Zirkel - `tables.py` darf keine Modelle
kennen, diese Datei muss es.
"""

from django.contrib.auth import get_user_model

from core.backend.platform.models import ModuleSettings, UserSettings
from core.backend.database.tables import Table

TABLES = {
    "user_settings": Table(
        UserSettings,
        ("user_id", "theme", "theme_saved_at", "brightness", "accent", "language",
         "created_at", "updated_at"),
        readonly=("user_id", "created_at", "updated_at"),
    ),
    # Eine Zeile je Modul. Der Browser filtert mit
    # `?module=eq.scripts` - und weil `module` eine gewoehnliche Spalte ist,
    # geht das ohne einen Sonderweg im Dialekt.
    #
    # Dass ein Modul hier theoretisch die Zeile eines anderen lesen koennte, ist
    # in Kauf genommen: es sind die Einstellungen **desselben** Benutzers, und
    # `Owned`-Scoping haelt sie von fremden Konten fern. Die Trennung hier ist
    # gegen versehentliches Ueberschreiben gerichtet, nicht gegen Neugier.
    "module_settings": Table(
        ModuleSettings,
        ("id", "user_id", "module", "values", "created_at", "updated_at"),
        readonly=("id", "user_id", "created_at", "updated_at"),
    ),
    # Die Konten, nur lesend und nur mit Namen - fuer alles, was gemeinsame
    # Daten einem Menschen zuordnet: „zugeteilt an", „angelegt von", der
    # Autor eines Chronik-Eintrags. Keine E-Mail, kein Passwort-Hash, keine
    # Rechte; angelegt werden Konten weiter nur im Admin.
    "team_members": Table(
        get_user_model(),
        ("id", "username", "first_name", "last_name"),
        readonly=("id", "username", "first_name", "last_name"),
        scope="shared",
        read_only=True,
        # Kunden mit Portal-Zugang gehören nicht zum Team.
        fixed={"portal_account__isnull": True},
    ),
}
