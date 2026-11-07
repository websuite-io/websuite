# Anmeldung über OIDC

Seit Core 1.3. modulstack.app kann Benutzer über einen OIDC-Anbieter anmelden. Damit gibt es ein
Konto für alles, und 2FA, Sperren und Passwörter verwaltet der Anbieter. Die lokale Anmeldung
bleibt daneben bestehen, als Notausgang für den Administrator. WebSuite nutzt Libre Workspace als
Anbieter: [Anmeldung über Libre Workspace](../websuite/anmeldung-libre-workspace.md).

**Eine Erweiterung des Core** (`core.oidc`, seit 1.3.1): Code in
[`core/extensions/oidc/backend/oidc.py`](../../core/extensions/oidc/backend/oidc.py), Tests in
`test_oidc.py`. Sie meldet ihren Weg (`/api/auth/oidc/…`) und sich als Anmeldedienst an
(`register_login_provider`); die Anmeldeseite fragt nur die Registry
([`LoginPage.svelte`](../../core/frontend/auth/LoginPage.svelte) über `/api/auth/config`). Unter
Einstellungen → Module und Apps → „Erweiterungen des Core“ lässt sie sich ausschalten: dann kein
Knopf, die Wege antworten mit 404, die Anmeldung mit Passwort bleibt. Der Name des Anbieters,
Scopes und Admin-Gruppe kommen aus dem Produkt (`oidc` in `product.json`); die Umgebung geht vor.

## Einrichten

**1. Beim Anbieter einen Client anlegen** – vertraulich, mit Geheimnis, Rückweg
`https://<adresse>/api/auth/oidc/callback`. Wie das bei Libre Workspace geht:
[Anmeldung über Libre Workspace](../websuite/anmeldung-libre-workspace.md).

**2. modulstack.app über die Umgebung einstellen:**

| Variable | Bedeutung | Vorgabe |
|---|---|---|
| `MODULSTACK_OIDC_ISSUER` | Wie der Anbieter sich nennt: `https://portal.<domain>/openid` | leer = kein OIDC |
| `MODULSTACK_OIDC_CLIENT_ID` | wie oben angelegt | — |
| `MODULSTACK_OIDC_CLIENT_SECRET` | wie oben; nur in der Umgebung, nie in einer Datei im Repo | — |
| `MODULSTACK_OIDC_LABEL` | Text des Knopfs | leer: „Mit {oidc} anmelden“, übersetzt; `{oidc}` ist `oidc.name` aus dem Produkt |
| `MODULSTACK_OIDC_SCOPES` | was der Anbieter herausgibt | aus dem Produkt (`oidc.scopes`), sonst `openid profile email` |
| `MODULSTACK_OIDC_ADMIN_GROUP` | Wer in dieser Gruppe ist, wird Administrator | aus dem Produkt (`oidc.admin_group`) |
| `MODULSTACK_OIDC_CA_BUNDLE` | eigene Zertifizierungsstelle als Datei - nur nötig, wenn der Server ihr nicht vertraut; sonst gelten die Zertifikate des Systems (seit 20.10.2026), auch die eines Caddy mit `tls internal` | — |

Zum Issuer: Er muss genau so lauten, wie der Anbieter sich selbst nennt – meist die öffentliche
Adresse, nicht `localhost` –, sonst stimmt die Prüfung nicht.

Fehlt eine der ersten drei Variablen, gibt es nur die lokale Anmeldung, und
`/api/auth/oidc/*` antwortet mit 404.

## Ablauf

Es ist der Code-Flow mit PKCE (S256), `state` und `nonce`:

1. Der Knopf führt zu `GET /api/auth/oidc/login?next=/dashboard`. Die Zufallswerte kommen in
   die Sitzung, dann geht es weiter zum Anbieter.
2. Der Anbieter schickt zurück an `GET /api/auth/oidc/callback`.
3. Der Server tauscht den Code beim Token-Endpunkt ein, mit Client-Geheimnis und
   PKCE-Verifier.
4. Wer angemeldet ist, sagt der Userinfo-Endpunkt.

Danach gilt eine gewöhnliche Sitzung wie bei der lokalen Anmeldung.

**Ohne JWT-Bibliothek:** Das ID-Token kommt direkt vom Token-Endpunkt und nicht über den
Browser. Deshalb ersetzt die TLS-Prüfung die Signaturprüfung (OIDC Core 3.1.3.7). Geprüft
werden `iss`, `aud`, `nonce`, `exp` und dass `sub` mit Userinfo übereinstimmt.

**Alle Aufrufe** an den Anbieter laufen über den
[ausgehenden Client](../../core/backend/outbound/__init__.py) (Zweck `core.oidc`). Sie stehen
im Protokoll, aber ohne Geheimnisse.

## Konten

- **Verknüpft wird über `sub`** (Tabelle `OidcIdentity`), nie über den Namen. Ein neuer Name
  beim Anbieter legt deshalb kein zweites Konto an.
- **Erste Anmeldung:** Es wird ein Konto mit dem Namen aus `preferred_username` angelegt, ohne
  lokales Passwort.
- **Gibt es den Namen schon lokal,** wird das Konto **nicht** übernommen, denn sonst stünde
  es jedem offen, der beim Anbieter so heisst. Die Meldung nennt die Kennung (`sub`).
  Ein Administrator verknüpft das Konto im Admin unter „Oidc identities“.
- **Bei jeder Anmeldung** kommen E-Mail, Name, Gruppen (als Django-Gruppen) und
  Administrator (`admin: true` oder die Admin-Gruppe → `is_staff`) neu vom Anbieter. Wem dort
  die Rechte genommen werden, der verliert sie hier bei der nächsten Anmeldung.
- **Gesperrt:** Ist ein Konto hier gesperrt (`is_active`), hilft auch die Anmeldung beim
  Anbieter nicht.

Auch die Freigabeseite für claude.ai (`/oauth/authorize`, siehe
[Schnittstellen](schnittstellen.md#oauth-für-claudeai)) bietet den Anmeldedienst an.

## Grenzen

- **Abmelden** beendet nur die Sitzung in modulstack.app, nicht die beim Anbieter. Wer
  danach erneut auf den Knopf klickt, ist ohne Passwort wieder drin.
- **Gruppen** kommen an, steuern aber noch nichts: Was eine Gruppe sehen darf, plant
  [Rollen und Gruppen](../roadmap/v1-3/index.md#rollen-und-gruppen).

## Einrichtung und Lizenz

Nach der ersten Anmeldung eines Administrators steht die Einrichtung (`/einrichtung`) mit Sprache
und Lizenz. Bis er der Lizenz zustimmt, gibt es keine Apps: Administratoren leitet die Hülle
dorthin, alle anderen sehen „Dieser Server wird noch eingerichtet“. Die Zustimmung steht in
`DATA_DIR/license.json` und gilt je Fassung (`LICENSE_VERSION` in
[`license.py`](../../core/backend/platform/license.py)).

| Endpunkt | Wer | Was |
|---|---|---|
| `GET /api/license` | angemeldet | Fassung, bestätigt ja/nein, von wem, wann |
| `POST /api/license/accept` | nur `is_staff` | bestätigt die aktuelle Fassung |
| `GET /api/license/text/<agpl\|terms\|trademarks\|commercial\|copyright>` | angemeldet | `LICENSE`, `licenses/ADDITIONAL-TERMS.md`, `licenses/TRADEMARKS.md`, `licenses/COMMERCIAL-LICENSING.md`, `COPYRIGHT.md` als Text |

Schlüssel (`ms_…`) erreichen `/api/license` nicht (`SESSION_ONLY`). Gesperrt wird nur in der
Oberfläche; Schlüssel und MCP setzen eine eingerichtete Installation voraus. Plan und Stand:
[Lizenzen, Einrichtung und zwei Sprachen](../roadmap/v1-3/lizenz-und-sprachen.md).

## Noch einmal anmelden

Vor Heiklem - etwa dem Öffnen einer Sicherung - reicht eine laufende Sitzung nicht. Ein Endpunkt
ruft `require_recent_login(request)` (`core/backend/accounts/reauth.py`); ist die letzte Anmeldung
älter als 15 Minuten, antwortet er 403 mit `"code": "reauth_required"`, und die Seite zeigt
`core/frontend/auth/ReauthDialog.svelte`:

- **lokales Konto:** das Passwort noch einmal (`POST /api/auth/reauth`),
- **Konto vom Anbieter (OIDC):** dort noch einmal bestätigen
  (`/api/auth/oidc/login?prompt=login&next=…`).

Jede Anmeldung - lokal oder über OIDC - setzt die Zeit neu. `/api/auth/me` nennt den Weg
(`reauth`: `password` oder `oidc`).

