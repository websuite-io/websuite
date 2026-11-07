# Portal-Konten

Seit Core 1.0.2 ([Roadmap 1.3](../roadmap/v1-3/index.md#portal-konten)). Ein Portal-Konto ist
ein Konto für Menschen **ausserhalb** des Teams — etwa Kunden im
[Kunden-Portal](../module/kunden-portal/index.md). Es meldet sich an derselben Stelle an, sieht
aber nur das Portal eines Moduls.

## Die Grenze

Für ein Portal-Konto ist **alles zu, ausser dem Freigegebenen** — eine Erlaubnisliste in
[`portal_gate.py`](../../core/backend/platform/portal_gate.py), als Middleware vor jeder
Anfrage:

| Erreichbar | Warum |
|---|---|
| `/api/auth/login`, `/logout`, `/me`, `/password`, `/config`, `/link`, `/avatar`, `/reauth` | anmelden (auch mit Anmeldelink), abmelden, eigenes Passwort und Profilbild, frisch anmelden vor Heiklem (seit 26.10.2026, etwa vor dem Anlegen von Zugängen) |
| `GET /api/brand…` | das Logo (ohnehin ohne Anmeldung lesbar) |
| Router seines Moduls mit `portal=True` | das Portal selbst |
| Router mit `portal=True` einer Erweiterung eines anderen Moduls, die sein Modul in `depends_on` nennt und die Berechtigung `portal` hat (`portal.serves_portal`, seit Core 1.3.8) | etwa die Bewertung nach „erledigt“ (`tickets.zufriedenheit`) am Anliegen im Portal |

Alles andere endet mit **403** — `/api/db` (auch gemeinsame Tabellen), Einstellungen,
Sicherung, Module, Verbindungen, Fehlermeldungen, Schlüssel, und ausserhalb von `/api` auch
`/admin`, `/docs`, `/mcp`, `/oauth`. Ein neuer Endpunkt des Core ist für Portal-Konten zu,
bis er in der Liste steht. Dazu:

- **Keine Schlüssel:** `access.find_key` nimmt für ein Portal-Konto keinen Schlüssel an, auch
  kein OAuth-Token.
- **Nie Admin:** `PortalAccount.save()` nimmt `is_staff` und `is_superuser` zurück.
- **Nicht im Team:** `team_members` zeigt Portal-Konten nicht (sonst stünden Kunden in jeder
  Auswahl „zugeteilt an“).

## Modell und Python

`core.PortalAccount` (Migration `core.0008`): `user` (zugleich Primärschlüssel), `module`,
`subject`, `company`, `created_at`, `created_by`. Was `subject` bedeutet, weiss nur das Modul — beim
Kunden-Portal ist es die Organisation im CRM. `company` (Core 1.3.5, Stufe 4) ist das Unternehmen
des Zugangs: er gehört nur ihm (`companies.member_ids`), meldet sich nur unter dessen Portal-Adresse
an, und Links und Absender seiner Mails kommen von dort (`platform/portal_brand.py`).

[`platform/portal.py`](../../core/backend/platform/portal.py):

```python
from core.backend.platform.portal import create_portal_user, require_subject

user = create_portal_user(username="kunde", email="…", password="…",
                          module="kundenportal", subject=str(org.id), created_by=request.user)

@portal_router.get("/tickets")
def tickets(request):
    organization_id = require_subject(request, "kundenportal")  # sonst 403
    ...
```

## Anmeldelink

Seit Core 1.3.2 (gewünscht am 25.10.2026) braucht ein Portal-Konto kein Passwort: es wird ohne
angelegt (`create_portal_user(..., password=None)`) und meldet sich über seinen **Anmeldelink** an.

- `issue_login_link(user)` stellt einen aus: 256 Bit Zufall (`new_secret`), gespeichert nur als
  SHA-256 in `ApiKey` mit der Art `link`. Ein neuer Link widerruft den alten;
  `revoke_login_links(user)` sperrt ihn, `has_login_link(user)` sagt, ob einer gilt.
- Die Adresse ist `/login/link#<geheimnis>` (`login_link_url`). Hinter `#` schickt der Browser das
  Geheimnis nie mit - es steht in keinem Protokoll und keinem `Referer`; die Seite nimmt es gleich
  wieder aus der Adresse.
- `POST /api/auth/link` tauscht es gegen eine Sitzung: mit CSRF (Login-CSRF), mit der Bremse
  gegen Raten (je Adresse), nur für aktive Portal-Konten, und mit einer Antwort, die nie sagt,
  warum ein Link nicht gilt. Als Bearer taugt der Link nicht - keine Erweiterung meldet die Art an.
- Die Seite meldet erst auf Klick an, nicht beim Öffnen - ein untergeschobener Link setzt
  niemanden still in ein fremdes Portal. Ist schon jemand angemeldet, sagt sie, wer.
- Ohne Passwort zeigt das Portal ein Banner, und der Link führt beim ersten Mal auf die
  Kontoseite. Das **erste** Passwort legt nur ein Portal-Konto ohne altes fest, und nur in einer
  frischen Sitzung (15 Minuten nach dem Link) - danach braucht jeder Wechsel das alte. Ein Konto
  aus dem Anmeldedienst setzt nie eines.
- Der Link gilt, bis der Kunde ein eigenes Passwort festlegt, das Team einen neuen ausstellt oder
  ihn sperrt. Ausstellen (auch Einladung und Start-Passwort) geht nur frisch angemeldet und nie mit
  API-Schlüssel (`session_only`).

## Anmelden mit Code

Seit Kunden-Portal 0.5 (Core 1.3.5, gewünscht am 27.10.2026) meldet die Seite eines Portals in zwei
Schritten an — unter der Portal-Adresse eines Unternehmens und unter `/login?portal` (dorthin schickt
`requireUser` jede Seite unter dem `href` eines Moduls mit `kind: 'portal'`); `/login` und
`/login?team` bleiben die Anmeldung des Teams. Logik in
[`accounts/portal_login.py`](../../core/backend/accounts/portal_login.py), Oberfläche
`core/frontend/auth/PortalLoginForm.svelte` und `portalLogin.ts`.

| Endpunkt | Was |
|---|---|
| `POST /api/auth/portal/start` `{email}` | `{"step": "password"}`, `{"step": "code", "minutes": 30, "resend_after": 60}` oder `{"step": "set_password"}` |
| `POST /api/auth/portal/password` `{email, password}` | anmelden wie `/login`, nur mit der Adresse; gleiche Bremse, `host_allows` |
| `POST /api/auth/portal/code` `{email, code}` | anmelden mit dem Code aus der Mail |

- **Gefunden** wird ein aktives Konto über den Benutzernamen (bei Portal-Zugängen die Adresse), sonst
  über die E-Mail-Adresse, wenn sie genau ein Konto hat, das sich unter dieser Adresse anmelden darf.
- **Gleiche Antwort:** unbekannt, gesperrt, fremdes Unternehmen und Team-Konto ohne Passwort antworten
  wie ein Portal-Zugang ohne Passwort — `code` oder `set_password`, ohne Mail. Den Code bekommen nur
  Portal-Zugänge ohne Passwort; gesendet wird nach der Antwort (`password_reset.in_background`).
  Der Passwortschritt verrät, dass es ein Konto mit Passwort gibt — hingenommen und gebremst.
- **Der Code** ist ein Anmeldelink anderer Art: `ApiKey` mit `kind="code"`, `key_hash` =
  HMAC-SHA-256(`SECRET_KEY`, `"<id>:<code>"`), `expires_at` in 30 Minuten, `attempts` zählt
  Fehlversuche (beim fünften widerrufen). Eingelöst unter `select_for_update`, danach widerrufen;
  ein neuer Code widerruft den alten, `revoke_login_links` (eigenes Passwort) Link und Codes.
- **Einstellung:** `Company.portal_code_login` (Vorgabe an; ändern nur frisch angemeldet). Unter der
  Portal-Adresse gilt die des Unternehmens, sonst nur, wenn alle Unternehmen den Code erlauben.
  Ohne Mailserver (`MAIL_CONFIGURED`) gibt es keinen Code.
- **Bremsen:** erste Schritte 30 je Browser in 15 Minuten; Codes je Adresse 5 und je Browser 10 in
  der Stunde, ein neuer frühestens nach 60 Sekunden; falsche Codes und Passwörter über `throttle`
  (IPv6 je /64-Netz). Dazu je Zugang höchstens 10 falsche Codes in 24 Stunden — danach ist die
  Code-Anmeldung für ihn aus (`code_locked`), bis er sich mit Passwort oder Anmeldelink anmeldet.
- **Gleicher Weg:** Code anlegen und Mail senden laufen immer erst nach der Antwort
  (`password_reset.in_background`, eigene Datenbankverbindung) — für unbekannte Adressen ebenso, nur
  ohne Wirkung.
- **Bewusst hingenommen:** Ein neuer Code widerruft den offenen — wer einen Code für eine fremde
  Adresse anfordert, macht den dort wartenden ungültig. Der Kunde fordert dann einen neuen an; die
  Bremsen je Adresse begrenzen, wie oft.
- **Mail:** im Namen und vom Absender des Unternehmens (`sender_of`), in der Sprache des Empfängers;
  nennt Code und Gültigkeit, kein Link. Der Code steht in keinem Protokoll.
- Tests: `core/backend/accounts/test_portal_login.py`.

## Zweiter Faktor

Seit Core 1.3.8 (für Kunden-Portal 0.5.0, 28.10.2026): TOTP nach RFC 6238 (30 Sekunden, 6 Ziffern,
SHA-1 - was jede Authenticator-App kann) mit zehn Wiederherstellungscodes, für jedes Konto, das sich
lokal anmeldet (Portal-Zugänge und Konten des Teams mit Passwort; Konten aus Libre Workspace haben ihn
dort). Logik in [`accounts/two_factor.py`](../../core/backend/accounts/two_factor.py), Endpunkte in
`two_factor_api.py`, Oberfläche `TwoFactorSettings.svelte` (Mein Konto → Passwort, Kontoseite des
Portals) und `TwoFactorStep.svelte` (Anmeldeseite, Anmeldelink).

| Endpunkt | Was |
|---|---|
| `POST /api/auth/2fa/verify` `{code}` | ohne Anmeldung: schließt die offene Anmeldung ab (Code aus der App oder Wiederherstellungscode) |
| `GET /api/auth/2fa` | Stand: `enabled`, `required`, `available`, `setup_required`, `recovery_left` |
| `POST /api/auth/2fa/setup` | neues Geheimnis und `otpauth://`-Adresse (frisch angemeldet) |
| `POST /api/auth/2fa/confirm` `{code}` | bestätigen - einmal die Wiederherstellungscodes |
| `POST /api/auth/2fa/recovery` `{code}` | neue Wiederherstellungscodes (frisch angemeldet, mit Code) |
| `DELETE /api/auth/2fa` `{code}` | abschalten (frisch angemeldet, mit Code, nie gegen die Pflicht) |

- **Wann:** nach **jedem** ersten Faktor - Passwort (`/login`, `/portal/password`), Code per Mail und
  Anmeldelink. Code und Link beweisen nur das Postfach; sonst setzte, wer es übernimmt, mit „Passwort
  vergessen“ den zweiten Faktor außer Kraft. Statt `login()` antwortet der Server `{"two_factor": true}`
  und merkt in der Sitzung die offene Anmeldung (5 Minuten, 5 Versuche); `410`, wenn keine offen ist.
- **Jeder Weg:** `TwoFactorMiddleware` meldet jede Sitzung eines Kontos mit zweitem Faktor ab, die ihn
  nicht bestanden hat - nach `/admin`, nach der Freigabe für claude.ai (die verweist ohnehin auf die
  App) und alle älteren Sitzungen, sobald er eingerichtet wird.
- **Pflicht:** `Company.portal_two_factor` (CRM → Einstellungen → Kunden-Portal, ändern frisch
  angemeldet). Ein Portal-Zugang ohne zweiten Faktor erreicht dann nur Anmeldung, Konto und Einrichtung
  (`SETUP_PATHS`), sonst 403 mit `code: two_factor_setup`; die Anmeldeseite zeigt die Einrichtung.
  Für Konten des Teams ist er freiwillig. Demo-Konten einer Demo richten keinen ein, die Pflicht gilt
  für sie nicht.
- **Speichern:** das Geheimnis mit AES-GCM, Schlüssel per HKDF aus `SECRET_KEY`
  ([`platform/sealed.py`](../../core/backend/platform/sealed.py); alte Schlüssel in
  `SECRET_KEY_FALLBACKS` gelten weiter); Wiederherstellungscodes (80 Bit) nur als SHA-256; ein
  angenommener Zeitschritt gilt nie wieder. Nicht in der Sicherung des Kontos. Wechselt `SECRET_KEY`
  ohne Fallback, gelten nur noch die Wiederherstellungscodes.
- **Bremsen:** falsche Codes je Konto und Adresse wie Passwörter (`throttle`), dazu je Konto über alle
  Adressen höchstens 10 in der Stunde - danach eine Stunde nichts.
- **Zurücksetzen:** das Team am Zugang im CRM (`DELETE /api/kundenportal/accounts/{id}/two-factor`,
  Admins, frisch angemeldet), für Konten des Teams `manage.py zweiter_faktor_zuruecksetzen <name>`;
  alle Sitzungen des Kontos enden. Protokoll `core.two_factor.enabled/.disabled/.reset/.recovery_used`.
- Tests: `core/backend/accounts/test_two_factor.py` (mit den Testwerten aus RFC 6238).

## Router fürs Portal

```python
register_router("/portal", portal_router, module="kundenportal", portal=True)
```

Braucht die Berechtigung `portal` in `module.json` — sonst startet der Server nicht. Die
Endpunkte prüfen selbst, wessen Daten sie herausgeben (`require_subject`); die Tür lässt nur
herein.

## Oberfläche

`/api/auth/me` nennt `portal: {"module": "…"}`. Die Hülle zeigt dann einen schlichten Rahmen
(Logo, Helligkeit, Abmelden) und leitet jede andere Adresse auf die Seite des Moduls, das sich
mit `kind: 'portal'` angemeldet hat. Das ist nur Bequemlichkeit — die Grenze zieht der Server.
