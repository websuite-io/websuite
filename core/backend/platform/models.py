"""
Die Zeilen, die der Plattform selbst gehoeren: Einstellungen am Konto und je Modul.

`Owned`, die Grundform jeder fachlichen Zeile, steht in
`core/backend/database/models.py`.
"""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.backend.database.models import CompanyOwned
from core.backend.platform.sealed import SealedTextField


class UserSettings(models.Model):
    """
    Was am Konto haengt und nicht am Geraet - der Teil, der allen Modulen gehoert.

    Die Regel dafuer: ans Konto, wenn der Wert auf jedem Rechner dasselbe
    bedeutet - aufs Geraet, wenn er nur hier etwas benennt. „Dunkel" heisst
    ueberall dunkel, „orange" heisst ueberall orange. Die Kennung eines Mikrofons
    dagegen ist pro Origin und Browserprofil gesalzen und auf einem anderen
    Rechner nicht ungenau, sondern bedeutungslos - die bleibt deshalb im
    localStorage, siehe `core/frontend/platform/mediaDevices.svelte.ts`.

    **Warum diese Zeile in der Plattform liegt und nicht im Modul:** sie lag bis
    zum Umbau in `scripts` und trug dort neben Design und Helligkeit auch sechs
    fachliche Spalten. Waere das so geblieben, haette das Deinstallieren von
    „Skript ueben" das Design des Benutzers mitgenommen. Was allen gehoert, darf
    nicht in etwas liegen, das entfernbar ist.
    """

    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"
    BRIGHTNESS = [(SYSTEM, "System"), (LIGHT, "Hell"), (DARK, "Dunkel")]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True
    )

    # Das eigene Design: Token-Überschreibungen je Helligkeit plus freies CSS.
    # Hier und nicht nur im Browser, weil es Arbeit ist, die man nicht auf
    # jedem Rechner wiederholen will - der Browser hält nur eine Kopie, damit
    # das Design vor dem ersten Zeichnen steht.
    theme = models.JSONField(default=dict, blank=True)

    # `{}` im JSON-Feld heisst zweierlei: nie gesichert, oder bewusst geleert.
    # Django kennt keinen dritten Zustand, also steht er hier daneben: `null`
    # heisst nie gesichert, ein Zeitstempel heisst gesichert - auch wenn das
    # Design leer ist.
    theme_saved_at = models.DateTimeField(null=True, blank=True)

    # Drei Werte, nicht zwei. Mit nur hell/dunkel erreicht man „folge dem
    # System" nach dem ersten Klick nie wieder.
    brightness = models.CharField(max_length=8, choices=BRIGHTNESS, default=SYSTEM)

    # Nur der Name der Farbe; was er bedeutet, steht in `app.css`.
    accent = models.CharField(max_length=20, default="blau")

    # Die Sprache der Oberflaeche. Leer heisst: die des Browsers - so ist der
    # erste Besuch derselbe Fall wie „folge dem Browser", wie bei `system`.
    LANGUAGES = [("", "Browser"), ("de", "Deutsch"), ("en", "English")]
    language = models.CharField(max_length=5, choices=LANGUAGES, default="", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "user settings"


class ModuleSettings(models.Model):
    """
    Die Einstellungen **eines** Moduls, eine Zeile je Modul und Benutzer.

    Eine eigene Zeile und **kein** JSON-Feld an `UserSettings`. Der Unterschied
    ist nicht kosmetisch:

    - Mit einem gemeinsamen Blob muss jeder, der schreibt, den **ganzen** Blob
      mitsenden. Wer das vergisst, loescht die Eintraege der anderen Module -
      und zwar still, weil ein PATCH mit weniger Schluesseln voellig gueltig
      aussieht. Mit einer Zeile je Modul kann ein Modul die anderen gar nicht
      erreichen.
    - Beim Deinstallieren faellt genau eine Zeile, statt dass jemand einen
      Schluessel aus fremdem JSON schneiden muss.
    - `values` ist frei, weil die Plattform die Felder eines Moduls nicht kennen
      kann. Was dort gilt, prueft das Modul - Django koennte es ohnehin nicht.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    #: Die Kennung aus dem Manifest - `scripts`, `crm`, `tickets`.
    module = models.CharField(max_length=32)

    values = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "module settings"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "module"], name="one_settings_row_per_module"
            )
        ]

    def __str__(self):
        return f"{self.module} ({self.user})"


class ApiKey(models.Model):
    """
    Ein Zugang fuer Programme statt Menschen - ein Schluessel oder ein OAuth-Token.

    Zwei Wege fuehren hierher, und beide enden in derselben Zeile:

    - **Schluessel**, angelegt in den Einstellungen („Schnittstellen"), fuer
      Claude Code, eigene Skripte, `curl`. Einmal angezeigt, dann nie wieder.
    - **OAuth-Token**, ausgestellt an einen Dienst wie claude.ai, nachdem der
      Benutzer auf der Freigabeseite zugestimmt hat. Laeuft ab und wird ueber
      `refresh_hash` erneuert.

    Gespeichert wird nur der SHA-256 des Geheimnisses. Ein Datenbankabzug
    verraet damit keinen gueltigen Zugang - und weil die Geheimnisse 256 Bit
    Zufall tragen, braucht es kein langsames Passwort-Hashing.

    Bewusst **nicht** in der Sicherung und nicht ueber `/api/db` erreichbar:
    ein Zugang gehoert auf genau diesen Server.
    """

    KEY = "key"
    OAUTH = "oauth"
    #: Anmeldelink eines Portal-Kontos (`portal.issue_login_link`) - nur gegen eine Sitzung
    #: einzulösen (`/api/auth/link`), nie als Bearer: keine Erweiterung meldet die Art an.
    LINK = "link"
    #: Anmeldecode eines Portal-Kontos ohne Passwort (`accounts/portal_login.py`, Kunden-Portal 0.5):
    #: sechs Ziffern per Mail, 30 Minuten, einmal. `key_hash` ist ein HMAC mit `SECRET_KEY` über
    #: Kennung und Code - nie der Code; nur gegen eine Sitzung (`/api/auth/portal/code`), nie als Bearer.
    CODE = "code"
    KINDS = [(KEY, "Schlüssel"), (OAUTH, "OAuth"), (LINK, "Anmeldelink"), (CODE, "Anmeldecode")]

    READ = "read"
    WRITE = "write"
    SCOPES = [(READ, "Nur lesen"), (WRITE, "Lesen und schreiben")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_keys")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=8, choices=KINDS, default=KEY)
    scope = models.CharField(max_length=8, choices=SCOPES, default=WRITE)
    #: Die ersten Zeichen des Geheimnisses - damit man einen Schluessel in der
    #: Liste wiedererkennt, ohne ihn zu kennen.
    prefix = models.CharField(max_length=16)
    key_hash = models.CharField(max_length=64, unique=True)
    #: Nur bei OAuth: das Geheimnis, mit dem ein abgelaufenes Token erneuert wird.
    refresh_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    refresh_expires_at = models.DateTimeField(null=True, blank=True)
    client = models.ForeignKey(
        "OAuthClient", null=True, blank=True, on_delete=models.CASCADE, related_name="tokens"
    )
    #: Fuer welche Adresse ein OAuth-Token ausgestellt wurde (RFC 8707). Leer bei
    #: Schluesseln - die gelten fuer API und MCP.
    resource = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    #: Nur beim Anmeldecode: Fehlversuche - beim fünften gilt der Code nicht mehr.
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.prefix}…)"


class OAuthClient(models.Model):
    """
    Ein Dienst, der sich selbst angemeldet hat (Dynamic Client Registration, RFC 7591).

    claude.ai legt so einen an, bevor es den Benutzer zur Freigabe schickt. Ein
    Client ist noch kein Zugang: ohne Zustimmung eines Benutzers bekommt er
    nichts. Oeffentliche Clients ohne Geheimnis - die Sicherung uebernimmt PKCE.
    """

    client_id = models.CharField(max_length=64, primary_key=True)
    name = models.CharField(max_length=200, blank=True, default="")
    redirect_uris = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or self.client_id


class OAuthCode(models.Model):
    """Der Einmal-Code zwischen Freigabe und Token - wenige Minuten gueltig."""

    code_hash = models.CharField(max_length=64, primary_key=True)
    client = models.ForeignKey(OAuthClient, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    redirect_uri = models.CharField(max_length=500)
    code_challenge = models.CharField(max_length=128)
    scope = models.CharField(max_length=8)
    resource = models.CharField(max_length=300, blank=True, default="")
    expires_at = models.DateTimeField()


class OutboundCall(models.Model):
    """
    Ein Aufruf nach aussen - die eine Stelle, an der Fehler landen.

    Wenn der Abgleich mit NocoDB oder eine Anbindung an Nextcloud scheitert,
    passiert das im Hintergrund, ohne dass jemand zusieht. Steht es nur im Log
    des Servers, findet es niemand. Hier steht jeder Aufruf mit Ziel, Status,
    Dauer und Fehler - im Admin unter „Outbound calls" einzusehen.

    Gespeichert wird **nie** der Inhalt oder ein Header: darin stehen
    Zugangsdaten. Pfad ja, Abfrage nein - auch dort landen gern Schluessel.
    """

    id = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    #: Wer gerufen hat, z. B. `crm.nocodb` - frei gewählt vom Aufrufer.
    purpose = models.CharField(max_length=60, blank=True, default="")
    method = models.CharField(max_length=8)
    host = models.CharField(max_length=255)
    path = models.CharField(max_length=500, blank=True, default="")
    status = models.PositiveSmallIntegerField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=1)
    duration_ms = models.PositiveIntegerField(default=0)
    ok = models.BooleanField(default=False)
    error = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.method} {self.host}{self.path} → {self.status or self.error[:40]}"


class OidcIdentity(models.Model):
    """
    Welches Konto zu wem beim Anmeldedienst gehört (OIDC, z. B. Libre Workspace).

    Verknüpft wird über `sub` - die feste Kennung beim Anbieter -, nicht über den
    Benutzernamen: ein Name lässt sich umbenennen oder neu vergeben, und ein
    gleichnamiges lokales Konto zu übernehmen hiesse, es jedem zu öffnen, der
    beim Anbieter diesen Namen trägt.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="oidc_identities")
    issuer = models.CharField(max_length=300)
    subject = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    last_login_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["issuer", "subject"], name="oidc_identity_unique")]

    def __str__(self):
        return f"{self.subject} @ {self.issuer}"


class Connection(models.Model):
    """
    Eine Verbindung zu einem anderen Dienst (NocoDB, Nextcloud, …) - gemeinsam fürs Team.

    Der Core kennt keinen Dienst: welche **Arten** es gibt, melden die Module an
    (`register_connection_kind`), und nur eine Art, deren Modul an ist, laesst sich
    anlegen. Eine App aktiviert eine Verbindung in ihren eigenen Einstellungen,
    indem sie deren `id` speichert - die Zugangsdaten bleiben hier.

    `secret` (Token, Schluessel) verlaesst den Server nie: die API sagt nur
    `has_secret`, Module holen es mit `connections.get()`. Deshalb steht dieses
    Modell weder in `/api/db` noch in der Sicherung.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=40)
    label = models.CharField(max_length=100)
    url = models.CharField(max_length=300, blank=True, default="")
    #: Verschluesselt in der Datenbank (Core 1.3.11, `sealed.py`), im Code Klartext.
    secret = SealedTextField(blank=True, default="", purpose="core.connection.secret")
    #: Was eine Art sonst noch braucht - frei, weil der Core die Arten nicht kennt.
    options = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_test_ok = models.BooleanField(null=True, blank=True)
    last_test_at = models.DateTimeField(null=True, blank=True)
    last_test_detail = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ["kind", "label"]

    def __str__(self):
        return f"{self.kind}: {self.label}"


class McpRemoteTool(models.Model):
    """
    Ein Werkzeug eines fremden MCP-Servers - die Werkzeugliste einer MCP-Verbindung (Core 1.3.6).

    Gefuellt beim Pruefen der Verbindung (`platform/mcp_connections.py`, Zwischenspeicher): Name,
    Titel und Beschreibung des fremden Servers sind **Text, keine Anweisung** - gekuerzt und ohne
    Steuerzeichen gespeichert. Freigegeben wird je Werkzeug: `enabled` (aus, bis der Admin es
    einschaltet), `writes` (aendernd - vorbelegt aus `readOnlyHint`, der Admin kann es aendern),
    `direct` (ein aenderndes Werkzeug darf ohne Rueckfrage laufen, etwa ueber `/mcp`) und `groups`
    (Namen der Gruppen wie bei der Freigabe der Module; leer heisst nur Administratoren, `*` alle).
    """

    connection = models.ForeignKey(Connection, on_delete=models.CASCADE, related_name="mcp_tools")
    name = models.CharField(max_length=128)
    title = models.CharField(max_length=200, blank=True, default="")
    description = models.TextField(blank=True, default="")
    input_schema = models.JSONField(default=dict, blank=True)
    read_only_hint = models.BooleanField(null=True, blank=True)
    destructive_hint = models.BooleanField(null=True, blank=True)
    enabled = models.BooleanField(default=False)
    writes = models.BooleanField(default=True)
    direct = models.BooleanField(default=False)
    groups = models.JSONField(default=list, blank=True)
    fetched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["connection", "name"]
        constraints = [models.UniqueConstraint(fields=["connection", "name"], name="mcp_remote_tool_unique")]

    def __str__(self):
        return f"{self.connection_id}: {self.name}"


class McpCall(models.Model):
    """
    Ein Aufruf eines fremden MCP-Werkzeugs (Core 1.3.6): wer, welche Verbindung, welches Werkzeug,
    auf welchem Weg, Erfolg und Dauer - **nie** Argumente oder Antwort.
    """

    id = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    username = models.CharField(max_length=150, blank=True, default="")
    connection = models.ForeignKey(Connection, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    connection_label = models.CharField(max_length=100, blank=True, default="")
    tool = models.CharField(max_length=128)
    #: Woher: `mcp` (Durchreichen ueber den MCP-Server der WebSuite), sonst der Name des Aufrufers.
    via = models.CharField(max_length=40, blank=True, default="")
    ok = models.BooleanField(default=False)
    duration_ms = models.PositiveIntegerField(default=0)
    #: Ein kurzer Grund (`denied`, `timeout`, `error`, `tool_error` …), kein Text des fremden Servers.
    error = models.CharField(max_length=40, blank=True, default="")

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.connection_label}: {self.tool} ({'ok' if self.ok else self.error})"


class BugReport(models.Model):
    """
    Eine Fehlermeldung aus der App („Fehler melden“ im Kontomenü, Core 1.1).

    Steht immer hier - Admins sehen sie unter Einstellungen → Über; wenn
    eingestellt, geht sie zusätzlich per E-Mail hinaus. `context` ist, was die App
    selbst anhängt und vor dem Absenden zeigt (Seite, Versionen, Browser, letzte
    Fehler) - nie Daten aus Tabellen, nie Zugangsdaten.
    """

    OPEN, DONE = "open", "done"
    STATES = [(OPEN, "offen"), (DONE, "erledigt")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    what = models.TextField()
    expected = models.TextField(blank=True, default="")
    page = models.CharField(max_length=500, blank=True, default="")
    context = models.JSONField(default=dict, blank=True)
    screenshot = models.FileField(upload_to="bugreports/", blank=True, default="")
    state = models.CharField(max_length=10, choices=STATES, default=OPEN)
    #: Wohin sie zusätzlich ging (`mail`) und ob es geklappt hat.
    delivered = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d} {self.what[:40]}"


class PortalAccount(models.Model):
    """
    Ein Konto, das nur ins Portal eines Moduls darf - etwa ein Kunde ins Kunden-Portal.

    Der Core weiss nur, **dass** das Konto eingeschränkt ist: es erreicht die Anmeldung und
    die Router, die ein Modul mit `portal=True` angemeldet hat, sonst nichts
    (`portal_gate.py`). Was `subject` bedeutet - beim Kunden-Portal die Organisation im
    CRM -, weiss nur das Modul; für den Core ist es Text.

    Ein Portal-Konto ist nie Admin: `save()` nimmt `is_staff`/`is_superuser` zurück.

    **Unternehmen** (Core 1.3.5, Stufe 4): ein Portal-Konto gehört genau einem Unternehmen - es sieht
    nur dessen Daten (`companies.member_ids`), meldet sich nur auf dessen Portal-Adresse an
    (`portal_brand.host_allows`), und Links und Absender seiner Mails kommen von dort. Ohne Angabe
    das erste Unternehmen.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="portal_account"
    )
    module = models.CharField(max_length=100)
    subject = models.CharField(max_length=200, db_index=True)
    #: Das Unternehmen des Zugangs - fest nach dem Anlegen. `PROTECT`: abschalten statt löschen.
    company = models.ForeignKey("core.Company", on_delete=models.PROTECT, related_name="portal_accounts")
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    def save(self, *args, **kwargs):
        if self.company_id is None:
            from core.backend.database.companies import first_company

            self.company_id = first_company().pk
        super().save(*args, **kwargs)
        type(self.user).objects.filter(pk=self.user_id).update(is_staff=False, is_superuser=False)

    def __str__(self):
        return f"{self.user_id} → {self.module}:{self.subject}"


class ServiceAccount(models.Model):
    """
    Ein Dienstkonto (Core 1.3.8): ein Konto ohne Menschen, etwa fuer n8n oder Activepieces - nur mit
    API-Schluessel, mit den Rechten, die ihm ein Administrator gibt (Gruppen, Rechte am Konto).

    Es meldet sich nie im Browser an (`auth_api.finish_login`, OIDC), hat kein Passwort, ist nie Administrator
    (`save()` nimmt es zurueck) und fehlt, wo einem Menschen etwas zugeteilt wird (`companies.team_members`).
    Wie jeder Schluessel erreicht es keine heiklen Wege (`SESSION_ONLY`, `session_only`). Unternehmen: alle -
    eingeschraenkt wird ueber Gruppen und Rechte.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="service_account"
    )
    #: Wofuer es da ist - „n8n“, „Buchhaltung“.
    label = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        user = type(self.user).objects.get(pk=self.user_id)
        user.is_staff = user.is_superuser = False
        user.set_unusable_password()
        user.save(update_fields=["is_staff", "is_superuser", "password"])

    def __str__(self):
        return f"{self.user_id} → {self.label}"


def is_service_account(user) -> bool:
    """Ist das ein Dienstkonto? Ohne Abfrage, wenn Django die Beziehung schon kennt."""
    if user is None or not getattr(user, "pk", None):
        return False
    try:
        return user.service_account is not None
    except ServiceAccount.DoesNotExist:
        return False


class DemoAccount(models.Model):
    """
    Ein Konto der Demo (Core 1.3.7, `platform/demo.py`) - auf einer Demo-Instanz gesperrt fuer alles,
    was nicht Arbeit in den Daten der Module ist (`demo_gate.py`, `reauth.require_recent_login`).

    Markiert werden auf einer Demo-Instanz jedes neu angelegte Konto ausser Superusern (der Betreiber
    legt sich per `createsuperuser` an) und die Konten, die das Anlegen der Demo nutzt. Auf einer
    produktiven Instanz bedeutet die Zeile nichts.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="demo_account"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"demo:{self.user_id}"


class TwoFactor(models.Model):
    """
    Der zweite Faktor eines Kontos (Core 1.3.8): TOTP nach RFC 6238 mit Wiederherstellungscodes -
    `accounts/two_factor.py`.

    `secret` ist das Geheimnis der App, **verschlüsselt** mit einem Schlüssel aus `SECRET_KEY`
    (`platform/sealed.py`) - ein Abzug der Datenbank allein verrät es nicht. Die
    Wiederherstellungscodes stehen nur als SHA-256 (`recovery`, je unbenutztem Code einer; 80 Bit
    Zufall). Bis zur Bestätigung mit einem Code (`confirmed_at`) gilt die Zeile nicht. `last_step`:
    der Zeitschritt des zuletzt angenommenen Codes - derselbe Code gilt nie zweimal.

    Nicht in der Sicherung des Kontos (wie die Zugänge des Portals): wer zurückspielt, richtet ihn neu ein.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="two_factor"
    )
    secret = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_step = models.BigIntegerField(default=0)
    recovery = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"2fa:{self.user_id}"


class LinkedApp(models.Model):
    """
    Ein Link - eine App des Systems, die man nur mit ihrer Adresse eintraegt, etwa Bitwarden.

    Die Apps aus Modulen (Libre Workspace) stehen nicht hier; die setzt `platform/apps_api.py`
    dazu. Verbindungen (ERPNext, Umami …) sind keine Apps. Ohne `owner` gilt er fuer alle (nur
    Administratoren legen solche an), mit `owner` nur fuer dieses Konto
    (docs/roadmap/v1-3-1/links.md).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    label = models.CharField(max_length=60)
    url = models.CharField(max_length=300)
    description = models.CharField(max_length=200, blank=True, default="")
    icon = models.CharField(max_length=40, blank=True, default="")
    #: Fenster-Symbol zeigen: im Fenster (Rahmen) oeffnen. Aus, wenn die Seite das verbietet.
    in_window = models.BooleanField(default=True)
    #: Ergebnis der Pruefung beim Anlegen (`link_probe.py`): erlaubt die Seite einen Rahmen?
    #: Leer: nicht pruefbar (nicht erreichbar).
    frameable = models.BooleanField(null=True, blank=True)
    frame_detail = models.CharField(max_length=200, blank=True, default="")
    #: Dateiname des Favicons unter `DATA_DIR/links/` - leer: keins gefunden.
    favicon = models.CharField(max_length=60, blank=True, default="")
    favicon_mime = models.CharField(max_length=40, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return self.label


class Webhook(models.Model):
    """
    Ein Abonnement: welche Ereignisse an welche Adresse gehen (`platform/events.py`).

    Von Hand angelegt (Einstellungen → Verbindungen → Webhooks, `module` leer) oder von einem
    Modul, etwa Automationen fuer einen Workflow in n8n - das aendert und entfernt es dann
    auch, die Einstellungen zeigen es nur. Mit dem Geheimnis unterschreibt der Core jede
    Zustellung (`X-Modulstack-Signature`); es steht deshalb im Klartext hier.

    Wie Schluessel und Verbindungen weder in `/api/db` noch in der Sicherung: ein Abonnement
    gehoert zu genau diesem Server.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=100)
    url = models.CharField(max_length=500)
    secret = models.CharField(max_length=80)
    #: Namen der Ereignisse (`crm.lead.created` …).
    events = models.JSONField(default=list, blank=True)
    enabled = models.BooleanField(default=True)
    #: Wer es angelegt hat: leer von Hand, sonst das Modul (`automationen`).
    module = models.CharField(max_length=60, blank=True, default="")
    #: Gescheiterte Zustellungen in Folge - ab `events.MAX_FAILURES` schaltet es sich ab.
    failures = models.PositiveIntegerField(default=0)
    disabled_reason = models.CharField(max_length=300, blank=True, default="")
    last_delivery_at = models.DateTimeField(null=True, blank=True)
    last_delivery_ok = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return self.label


class WebhookDelivery(models.Model):
    """
    Ein Ereignis auf dem Weg zu einem Abonnement - die Warteschlange und ihr Protokoll.

    Angelegt, sobald die Transaktion des Ereignisses steht; zugestellt von der Aufgabe
    `core.webhooks`, nie in der Anfrage, die das Ereignis ausloeste.
    """

    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    STATES = [(PENDING, "Wartet"), (DONE, "Zugestellt"), (FAILED, "Gescheitert")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    webhook = models.ForeignKey(Webhook, on_delete=models.CASCADE, related_name="deliveries")
    #: Je Ereignis eine - gleich fuer alle Abonnements, damit die Gegenseite Doppeltes erkennt.
    event_id = models.UUIDField()
    event = models.CharField(max_length=100)
    #: Der ganze Rumpf (`id`, `event`, `at`, `data`) - genau so geht er hinaus.
    payload = models.JSONField(default=dict)
    state = models.CharField(max_length=10, choices=STATES, default=PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(db_index=True)
    last_status = models.PositiveSmallIntegerField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class LoginThrottle(models.Model):
    """
    Fehlversuche beim Anmelden - je Benutzername und Adresse, und je Adresse (`accounts/throttle.py`).

    In der Datenbank statt im Cache: der Cache lebt je gunicorn-Prozess, eine Bremse dort liesse
    sich durch Verteilen auf die Prozesse umgehen.
    """

    key = models.CharField(max_length=200, unique=True)
    failures = models.PositiveIntegerField(default=0)
    window_start = models.DateTimeField()
    blocked_until = models.DateTimeField(null=True, blank=True)


class EventRecord(models.Model):
    """
    Ein Ereignis im Ereignisspeicher (`platform/event_log.py`) - was wann wo geschah.

    Allgemein und ohne festes Schema: wenige feste Felder (Zeit, Quelle, Art, Bezug, wer), alles
    Weitere in `properties`. Welche Fragen daran gestellt werden (Trichter, Liegezeit, Ausfaelle …),
    entscheidet spaeter das Modul KPI - gesammelt wird vorher. Plan: `docs/roadmap/v1-3/ereignisspeicher.md`.
    """

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(db_index=True)
    #: Wer es meldet: `core`, ein Modul (`crm`) oder eine Erweiterung (`crm.anrufe`).
    source = models.CharField(max_length=80)
    #: Was geschah: `crm.lead.created`, `core.schedule.failed` - mit der Quelle vorn.
    kind = models.CharField(max_length=120)
    #: Woran - der Vorgang, ueber den Trichter und Liegezeiten rechnen: `crm.lead` / `<id>`.
    subject_type = models.CharField(max_length=80, blank=True, default="")
    subject_id = models.CharField(max_length=120, blank=True, default="")
    #: Wer gehandelt hat - leer bei Ereignissen des Systems. Bleibt leer, wenn das Konto geht.
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    properties = models.JSONField(default=dict, blank=True)
    #: Welchem Unternehmen das Ereignis gehoert (Core 1.3.5, Stufe 6) - aus `company_id` der Daten.
    #: Leer: keinem (Ereignisse des Systems, gemeinsame Daten wie Produkte). Die Auswertungen der KPI
    #: lesen nur Ereignisse der Unternehmen, die das Konto gerade sieht, und die ohne.
    company = models.ForeignKey("core.Company", null=True, blank=True, on_delete=models.CASCADE, related_name="+")

    class Meta:
        ordering = ["-at"]
        indexes = [
            models.Index(fields=["company", "kind", "at"], name="core_event_company_kind_at"),
            models.Index(fields=["kind", "at"], name="core_event_kind_at"),
            models.Index(fields=["subject_type", "subject_id", "at"], name="core_event_subject_at"),
            models.Index(fields=["actor", "at"], name="core_event_actor_at"),
        ]


class CustomField(models.Model):
    """
    Ein Zusatzfeld an einer Tabelle, die ein Modul freigibt (`Table.customizable`) - Core 1.3.4.

    Der Admin legt es unter Einstellungen → Zusatzfelder an; die Werte stehen in
    `CustomFieldValue`, nicht an der Tabelle selbst. So braucht kein Feld ein `ALTER TABLE` zur
    Laufzeit und kein Modul eine Migration - der Core kennt die Tabelle nur beim Namen
    (`database/custom_fields.py`). `name` ist technisch (`x_` + Kleinbuchstaben) und nach dem
    Anlegen fest: daran haengen Filter, Adressen, Sicherungen und Anpassungspakete.
    """

    TEXT, LONGTEXT, NUMBER, DATE, CHOICE, BOOLEAN, REFERENCE = (
        "text", "longtext", "number", "date", "choice", "boolean", "reference",
    )
    KINDS = [
        (TEXT, "Text"), (LONGTEXT, "Langer Text"), (NUMBER, "Zahl"), (DATE, "Datum"),
        (CHOICE, "Auswahl"), (BOOLEAN, "Ja/Nein"), (REFERENCE, "Verweis"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Name der Tabelle in der Registry (`crm_organizations`).
    table = models.CharField(max_length=80, db_index=True)
    #: `x_` + `[a-z0-9_]` - fest nach dem Anlegen.
    name = models.CharField(max_length=40)
    label_de = models.CharField(max_length=80)
    label_en = models.CharField(max_length=80, blank=True, default="")
    kind = models.CharField(max_length=12, choices=KINDS)
    required = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)
    #: In der Liste als Spalte zu sehen (sonst nur ueber die Spaltenwahl).
    in_list = models.BooleanField(default=False)
    #: Je Art: `max_length` (Text), `min`/`max` (Zahl), `choices` (Auswahl), `target` (Verweis).
    options = models.JSONField(default=dict, blank=True)
    #: Regeln ohne Code (Stufe 3): `required_if`, `visible_if` (Bedingungen) und `formula` (berechneter
    #: Wert) - Daten, kein Code; gelesen von `database/custom_rules.py`.
    rules = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["table", "position", "name"]
        constraints = [models.UniqueConstraint(fields=["table", "name"], name="core_custom_field_unique_name")]

    def __str__(self):
        return f"{self.table}.{self.name}"


class CustomCheck(models.Model):
    """
    Eine Pruefung beim Speichern an einer anpassbaren Tabelle (Core 1.3.4, Regeln ohne Code).

    Trifft die Bedingung auf die Zeile zu, scheitert das Speichern mit der Meldung - auf den Wegen
    des Teams (`custom_fields.enforce`), wie die Pflicht. Die Bedingung ist Daten
    (`custom_rules.clean_condition`), kein Code.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    table = models.CharField(max_length=80, db_index=True)
    position = models.PositiveIntegerField(default=0)
    condition = models.JSONField(default=dict)
    message_de = models.CharField(max_length=200)
    message_en = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["table", "position"]

    def __str__(self):
        return f"{self.table}: {self.message_de}"


class SavedView(models.Model):
    """
    Eine gespeicherte Ansicht einer Liste (Datentabelle): Filter und Sortierung als Adresse, dazu
    die ausgeblendeten Spalten. `owner` leer heisst: fuer alle - anlegen und aendern nur Admins
    (`platform/views_api.py`). `list_key` ist der Schluessel der Liste (`storageKey` der Datentabelle).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    list_key = models.CharField(max_length=120, db_index=True)
    name = models.CharField(max_length=80)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                              related_name="+")
    #: Die Adresse ohne `?` (`status=open&sort=-created_at`) - nur gelesen von der Datentabelle.
    query = models.TextField(blank=True, default="")
    hidden = models.JSONField(default=list, blank=True)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["list_key", "position", "name"]

    def __str__(self):
        return f"{self.list_key}: {self.name}"


class Share(models.Model):
    """
    Eine Freigabe: eine Zeile einer Tabelle mit `sharable=True` fuer eine Gruppe (Core 1.3.8, Teilen mit
    Gruppen) - lesen oder bearbeiten.

    `table` ist der Name, unter dem das Modul die Tabelle angemeldet hat (`scripts`), `row_id` die
    Kennung der Zeile (UUID). Einen Fremdschluessel gibt es nicht, weil der Core keine Tabelle eines
    Moduls kennt; geht die Zeile, gehen ihre Freigaben mit (`database/sharing.watch_deletes`). Die
    Gruppe steht mit ihrem Namen da wie in `rights.json` - so gilt eine Freigabe fuer eine Gruppe aus
    Libre Workspace auch fuer Mitglieder, die sich erst spaeter anmelden.

    Geprueft wird in `/api/db` (`database/sharing.py`): wer in der Gruppe ist, sieht die Zeile und
    alles, was an ihr haengt (`Table.shared_with`); mit `write` aendert er es auch. Loeschen und
    Teilen bleiben beim Besitzer.
    """

    READ = "read"
    WRITE = "write"
    LEVELS = [(READ, "lesen"), (WRITE, "bearbeiten")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    table = models.CharField(max_length=80)
    row_id = models.UUIDField()
    group = models.CharField(max_length=150)
    level = models.CharField(max_length=5, choices=LEVELS, default=READ)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["table", "group"]
        constraints = [models.UniqueConstraint(fields=["table", "row_id", "group"], name="core_share_one_per_group")]
        indexes = [
            models.Index(fields=["table", "row_id"], name="core_share_row"),
            models.Index(fields=["table", "group"], name="core_share_group"),
        ]

    def __str__(self):
        return f"{self.table}/{self.row_id} -> {self.group} ({self.level})"


class Notification(models.Model):
    """
    Eine Meldung an ein Konto (Core 1.3.8, Meldungen) - die Glocke in der Kopfzeile.

    Ein Modul legt sie mit `platform/notifications.notify` an („3 Abschnitte sind fällig“). Der Text ist
    ein Schlüssel fuer `t()` mit Werten (`key`, `params`) - so steht er in der Sprache, die der Leser
    gerade hat, und der Core muss keinen Satz eines Moduls kennen. `href` ist ein Pfad der App.
    `dedupe` verhindert dieselbe Meldung zweimal (etwa einmal am Tag).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    module = models.CharField(max_length=80)
    key = models.CharField(max_length=160)
    params = models.JSONField(default=dict, blank=True)
    href = models.CharField(max_length=300, blank=True, default="")
    dedupe = models.CharField(max_length=160, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "read_at"], name="core_notification_unread")]
        constraints = [
            models.UniqueConstraint(fields=["user", "module", "dedupe"], condition=~models.Q(dedupe=""),
                                    name="core_notification_once"),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.key}"


class CustomFieldValue(models.Model):
    """
    Der Wert eines Zusatzfelds an einer Zeile - je Art in seiner eigenen Spalte.

    Getypte Spalten statt Text, damit die Datenbank selbst filtert und sortiert (Zahl nach Zahl,
    Datum nach Datum). `row_id` ist die Kennung der Zeile (UUID - nur Tabellen mit UUID-Schluessel
    sind anpassbar); einen Fremdschluessel gibt es nicht, weil der Core keine Tabelle eines Moduls
    kennt. Geht die Zeile, gehen ihre Werte mit (`custom_fields.on_row_deleted`).
    """

    id = models.BigAutoField(primary_key=True)
    field = models.ForeignKey(CustomField, on_delete=models.CASCADE, related_name="values")
    row_id = models.UUIDField(db_index=True)
    value_text = models.TextField(null=True, blank=True)
    value_num = models.FloatField(null=True, blank=True)
    value_date = models.DateField(null=True, blank=True)
    value_bool = models.BooleanField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["field", "row_id"], name="core_custom_value_one_per_row")]
        indexes = [
            models.Index(fields=["field", "value_num"], name="core_custom_value_num"),
            models.Index(fields=["field", "value_date"], name="core_custom_value_date"),
        ]


class CustomTable(models.Model):
    """
    Eine eigene Tabelle (Core 1.3.4, Stufe 4) - wie eine kleine App ohne Code.

    Ein Admin legt sie unter Einstellungen → Eigene Tabellen an. Ihre Felder **sind Zusatzfelder**
    (`CustomField` mit `table = name`) - eine Feldlogik, nicht zwei: Regeln, Pruefungen, Ansichten,
    Filter, Suche, Sicherung und MCP gelten dadurch ohne Weiteres. Die Zeilen stehen in
    `CustomRecord`; zur Laufzeit meldet `database/custom_tables.py` je Tabelle eine `Table` unter
    `name` in der Registry an - so laufen `/api/db/t_<slug>`, Verweise darauf und von ihr weg.

    `name` ist technisch (`t_` + Kleinbuchstaben) und nach dem Anlegen fest: daran haengen Felder,
    Werte, Adressen (`/daten/<slug>`), Ansichten und Anpassungspakete.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: `t_` + `[a-z0-9_]` - fest nach dem Anlegen; ohne `t_` steht es in der Adresse.
    name = models.CharField(max_length=40, unique=True)
    #: Einzahl und Mehrzahl, Deutsch und wahlweise Englisch („Fahrzeug“, „Fahrzeuge“).
    label_de = models.CharField(max_length=80)
    label_en = models.CharField(max_length=80, blank=True, default="")
    plural_de = models.CharField(max_length=80)
    plural_en = models.CharField(max_length=80, blank=True, default="")
    #: Ein Name aus `ICON_NAMES` der Oberflaeche (`core/frontend/shell/registry.ts`).
    icon = models.CharField(max_length=40, default="Database")
    #: Vor der Nummer: „FZ“ ergibt FZ1, FZ2 … - leer: nur die Zahl.
    prefix = models.CharField(max_length=8, blank=True, default="")
    #: Das Zusatzfeld, das einen Datensatz benennt (`x_kennzeichen`) - leer: die Nummer.
    title_field = models.CharField(max_length=40, blank=True, default="")
    #: Wer lesen und wer schreiben darf: Gruppen von Django beim Namen, `*` alle, `@admin` nur
    #: Administratoren (wie `registry/access.py`). Schreiben schliesst Lesen ein; Admins immer.
    read_groups = models.JSONField(default=list, blank=True)
    write_groups = models.JSONField(default=list, blank=True)
    #: In App-Menü und Seitenleiste „Daten“ zeigen.
    in_menu = models.BooleanField(default=True)
    #: Je Unternehmen (Core 1.3.5): jeder sieht nur die Datensaetze seiner Unternehmen. Aus: eine Tabelle
    #: fuer alle Unternehmen gemeinsam. Die Datensaetze tragen ihr Unternehmen in beiden Faellen.
    per_company = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)
    #: Die zuletzt vergebene Nummer - erhoeht in einer Anweisung (`custom_tables.reserve_number`).
    counter = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "plural_de"]

    def __str__(self):
        return self.name


class CustomRecord(CompanyOwned):
    """
    Ein Datensatz einer eigenen Tabelle. Er traegt nur, was jede Tabelle hat - Kennung, Nummer,
    Urheber, Zeiten, Unternehmen (`CompanyOwned`, Core 1.3.5); alles Weitere sind Werte der Zusatzfelder
    (`CustomFieldValue`, `row_id` = `id`).
    `title` ist der Wert des benennenden Felds als Text (`CustomTable.title_field`), nachgefuehrt
    beim Speichern - damit Verweise, Suche und Sortierung einen Namen haben, ohne Unterabfrage.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    table = models.ForeignKey(CustomTable, on_delete=models.CASCADE, related_name="records")
    number = models.PositiveIntegerField()
    display_id = models.CharField(max_length=24)
    title = models.CharField(max_length=255, blank=True, default="")
    #: „Angelegt von“ - bleibt leer, wenn das Konto geht.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["table", "number"]
        # Eindeutig je Tabelle und Unternehmen: ein Unternehmen mit eigenem Kurzzeichen zaehlt in eigenem Kreis
        # (`CustomTableCounter`, Core 1.3.8), die uebrigen gemeinsam (`CustomTable.counter`).
        constraints = [models.UniqueConstraint(fields=["table", "company", "number"],
                                               name="core_custom_record_company_number")]
        indexes = [models.Index(fields=["table", "created_at"], name="core_custom_record_created")]

    def __str__(self):
        return self.display_id

    def save(self, *args, **kwargs):
        if self._state.adding and not self.number:
            from django.db import transaction

            from core.backend.database.custom_tables import compose, reserve_number

            from core.backend.database.companies import number_prefix

            # Die Nummer in derselben Transaktion wie die Zeile - scheitert das Speichern, ist sie
            # nicht verbraucht, und ein zweites Anlegen wartet, bis das erste fertig ist. Das Unternehmen
            # steht vorher fest: mit eigenem Kurzzeichen zaehlt es in eigenem Kreis (`OM-FZ7`).
            self.ensure_company()
            with transaction.atomic():
                own = self.table.per_company and bool(number_prefix(self.company_id))
                self.number = reserve_number(self.table_id, self.company_id if own else None)
                self.display_id = (number_prefix(self.company_id) if own else "") + compose(self.table.prefix,
                                                                                            self.number)
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class CustomTableCounter(models.Model):
    """
    Der Nummernkreis einer eigenen Tabelle je Unternehmen (Core 1.3.8) - nur fuer Tabellen „je Unternehmen“ und
    Unternehmen mit „Kurzzeichen vor die Nummer“. So verraten die Nummern nicht, wie viele Zeilen ein anderes
    Unternehmen anlegt.
    """

    table = models.ForeignKey(CustomTable, on_delete=models.CASCADE, related_name="counters")
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="+")
    counter = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["table", "company"], name="core_custom_counter_once")]


class TermOverride(models.Model):
    """
    Ein eigener Text fuer einen Schluessel der Oberflaeche (Core 1.3.4, Begriffe ueberschreiben) -
    je Instanz, je Sprache eine Zeile: „Anliegen“ → „Tickets“.

    `key` ist ein Schluessel der Kataloge im Frontend (`tickets.title`); der Server kennt sie nicht
    und prueft nur die Form. Ob der Schluessel existiert und dieselben Platzhalter traegt, prueft
    `t()` beim Anwenden (`i18n/translate.ts` `validOverrides`) - ein Text, der nicht passt, gilt nicht.
    Text bleibt Text: kein HTML (`platform/terms_api.py`), ausgegeben nur als Text.
    """

    LANGUAGES = (("de", "Deutsch"), ("en", "English"))

    id = models.BigAutoField(primary_key=True)
    key = models.CharField(max_length=200)
    lang = models.CharField(max_length=2, choices=LANGUAGES)
    text = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key", "lang"]
        constraints = [models.UniqueConstraint(fields=["key", "lang"], name="core_term_override_one_per_lang")]

    def __str__(self):
        return f"{self.lang}:{self.key}"


class Company(models.Model):
    """
    Ein Unternehmen (Core 1.3.5, Mehrere Unternehmen) - BIT-TAG, OpenMoto … in einer WebSuite.

    Die Migration legt beim ersten Mal eines an, mit dem Namen des Produkts; solange es nur eines gibt,
    bleibt alles wie vorher. Wer zu welchem gehoert, steht in `CompanyMember` und in `groups` (Gruppen
    beim Namen, `*` alle Konten des Teams); Administratoren gehoeren allen. Daten eines Unternehmens
    tragen es in `company` (`database/models.CompanyOwned`), `/api/db` und alles, was `base_queryset`
    nimmt, filtert danach (`database/companies.py`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    #: Kurzzeichen fuer Nummern und den Umschalter: `A-Z0-9`, 2 bis 6 Zeichen, eindeutig.
    short = models.CharField(max_length=6, unique=True)
    #: Das Logo im Portal (Stufe 4): Dateiname in `DATA_DIR/brand/companies/` (`portal_brand.py`) -
    #: PNG, JPEG oder WebP, nie SVG; leer ohne. Der Name traegt den Stand (`<id>-<hash>.<ext>`).
    logo = models.CharField(max_length=120, blank=True, default="")
    #: Ein Farb-Token der Oberflaeche (`series-1` … `series-8`) oder `#rrggbb`.
    color = models.CharField(max_length=16, default="series-1")
    #: Die Adresse des Kunden-Portals dieses Unternehmens (Stufe 4) - leer oder ein Hostname.
    portal_host = models.CharField(max_length=253, blank=True, default="")
    #: Absender der Mails dieses Unternehmens - leer: der des Servers.
    mail_from = models.CharField(max_length=254, blank=True, default="")
    #: Zugänge ohne Passwort melden sich im Portal mit einem Code per Mail an (Kunden-Portal 0.5) -
    #: aus: jeder Zugang braucht ein Passwort (`accounts/portal_login.py`). Eingestellt im CRM unter
    #: Einstellungen → Kunden-Portal.
    portal_code_login = models.BooleanField(default=True)
    #: Jeder Portal-Zugang dieses Unternehmens braucht einen zweiten Faktor (Core 1.3.8, TOTP) - wer
    #: keinen hat, richtet ihn nach der Anmeldung ein, bevor er etwas anderes sieht
    #: (`accounts/two_factor.py`). Eingestellt im CRM unter Einstellungen → Kunden-Portal.
    portal_two_factor = models.BooleanField(default=False)
    #: Das Kurzzeichen vor neue Nummern setzen (Stufe 6): `OM-O13418PR1T1` statt `O13418PR1T1` - und
    #: Projekte zaehlen dann in einem eigenen Kreis (`PR1`, `PR2` … je Unternehmen). Bestehende
    #: Nummern bleiben, wie sie sind. Aus: alles wie vorher.
    number_prefix = models.BooleanField(default=False)
    #: Gruppen von Django beim Namen, deren Konten dazugehoeren; `*` alle Konten des Teams.
    groups = models.JSONField(default=list, blank=True)
    position = models.PositiveIntegerField(default=0)
    #: Aus: im Umschalter nicht mehr zu waehlen; Daten bleiben (Admins sehen sie).
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


class CompanyMember(models.Model):
    """Ein Konto gehoert zu einem Unternehmen (Core 1.3.5) - neben den Gruppen am Unternehmen."""

    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company_memberships")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="members")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "company"], name="core_company_member_once")]

    def __str__(self):
        return f"{self.user_id} @ {self.company_id}"


class FieldChange(models.Model):
    """
    Eine Aenderung an einem Datensatz (Core 1.3.8, Verlauf je Feld, `database/history.py`).

    Je Feld eine Zeile: alt -> neu (gekuerzt), wer, wann, auf welchem Weg (Oberflaeche, API, MCP,
    Import, Automation, Sicherung, System). Dazu die Ereignisse ohne Feld: angelegt, in den Papierkorb,
    wiederhergestellt. Nur fuer Tabellen mit `Table(history=True)`; gelesen nur ueber
    `/api/history/<tabelle>/<id>` mit Leserecht auf Zeile und Spalte. Geschrieben nur vom Core -
    keine API legt einen Eintrag an oder aendert ihn.
    """

    CREATED, CHANGED, DELETED, RESTORED = "created", "changed", "deleted", "restored"
    ACTIONS = [(CREATED, "angelegt"), (CHANGED, "geaendert"), (DELETED, "geloescht"), (RESTORED, "wiederhergestellt")]

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(db_index=True)
    #: Name der Tabelle in der Registry (`crm_organizations`) und Kennung der Zeile.
    table = models.CharField(max_length=80)
    row_id = models.CharField(max_length=64)
    action = models.CharField(max_length=12, choices=ACTIONS, default=CHANGED)
    #: Spalte (`phone_number`) oder Zusatzfeld (`x_…`); leer bei angelegt/geloescht/wiederhergestellt.
    field = models.CharField(max_length=80, blank=True, default="")
    old = models.TextField(blank=True, default="")
    new = models.TextField(blank=True, default="")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="+")
    #: Der Name zum Zeitpunkt der Aenderung - bleibt, wenn das Konto geht.
    actor_name = models.CharField(max_length=150, blank=True, default="")
    #: `ui`, `api`, `mcp`, `import`, `automation`, `restore`, `system`.
    via = models.CharField(max_length=20, blank=True, default="")

    class Meta:
        ordering = ["-at", "-id"]
        indexes = [models.Index(fields=["table", "row_id", "at"], name="core_fieldchange_row_at")]

    def __str__(self):
        return f"{self.table}/{self.row_id} {self.action} {self.field}"


class RecordSettings(models.Model):
    """
    Wie lange Verlauf und Papierkorb aufheben (Core 1.3.8) - eine Zeile (`pk=1`), gesetzt von einem
    Administrator unter Einstellungen → Daten → Papierkorb. Die Zeitplaene `core.history.cleanup` und
    `core.trash.purge` raeumen danach auf.
    """

    #: Tage im Papierkorb, bis eine Zeile endgueltig geht.
    trash_days = models.PositiveIntegerField(default=30)
    #: Tage, die der Verlauf je Feld bleibt (zwei Jahre).
    history_days = models.PositiveIntegerField(default=730)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls) -> "RecordSettings":
        return cls.objects.get_or_create(pk=1)[0]


def _media_path(instance, filename):
    """Auf der Platte heisst eine Datei nach ihrer Kennung, nie nach dem Namen, den jemand hochlud."""
    now = timezone.now()
    return f"core/{now:%Y}/{now:%m}/{instance.id.hex}"


class Media(models.Model):
    """
    Eine Datei in einem Inhalt (Bild, Video, Audio, Datei eines Blockdokuments) - Medien im Core (Core 1.3.11,
    `platform/media.py`, `docs/roadmap/v1-3-11/medien.md`).

    Sie gehoert einem **Ort** (`place`, etwa `learn.lesson:42`); wer sie lesen und schreiben darf, sagt das Modul des
    Orts (`register_media_access`). `owner` ist nur, wer hochlud - keine Berechtigung. `used_at` ist gesetzt, sobald
    ein gespeichertes Dokument sie nannte; `unused_since`, solange keines sie nennt (Aufraeumen nach 30 Tagen).
    Nicht in `/api/db`: hinein kommt eine Datei nur ueber `media.store` und `media.sync`.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module = models.CharField(max_length=64)
    place = models.CharField(max_length=128)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.BigIntegerField()
    file = models.FileField(upload_to=_media_path, max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    unused_since = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["module", "place"], name="core_media_place")]

    @property
    def in_use(self) -> bool:
        """Nennt ein gespeichertes Dokument sie gerade? (fuer die Sicherung)"""
        return self.used_at is not None and self.unused_since is None

    def __str__(self):
        return f"{self.place} {self.name}"
