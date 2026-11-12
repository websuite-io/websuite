# Core und WebSuite trennen

**Stand:** Plan vom 23. Oktober 2026. Gehört zu [Core 1.3.2](index.md); baut auf
[Module aus eigenen Repositories](../v1-3/repositories.md) und [Namen](../../namen.md) auf.

!!! note "Zwei Repositories verworfen am 30.10.2026 – siehe [1.3.9 — Ein Repository](../v1-3-9/index.md)"
    Entschieden: **ein** Repository `websuite-io/websuite` mit Core, allen Modulen,
    Produkt und Doku. Verworfen sind damit das eigene Repository für den Core (Stufe 8), `core.lock`,
    `core:check` und `core:update` (Stufe 7), der Umzug der Tags und der Updater nach der Version des
    Produkts (Stufe 6, [Der Server zieht um](#der-server-zieht-um)), die ersten getrennten Releases
    (Stufe 9) und die Doku je Repository. Die Abschnitte bleiben als Verlauf.

    **Seit 8.11.2026** gibt es `websuite-io/modulstack` doch – als **veröffentlichte Kopie** des Core, nicht als
    Ort der Entwicklung: mit jeder Community-Version kommt der Core ohne Module dorthin
    ([Kanäle](../v1-3/kanaele.md#öffentlich-nur-community-entschieden-7112026)).

    **Weiter gilt**, weil es im Code trennt und kein zweites Repository braucht: der Core kennt kein
    Modul, Core-Erweiterungen und Erweiterungen des Produkts (Stufen 1–3), Produkt-Ordner
    `products/<produkt>/`, der Core allein mit der Vorlage `core/starter/` (Stufe 5, ohne den Umzug nach
    `products/starter/`), die Doku geteilt nach Ordnern mit `mkdocs.core.yml` (Stufe 3a), die
    WebSuite-Erweiterungen (Stufe 4) und getrennt gezählte Versionen von Core, WebSuite und Modulen —
    sie reisen zusammen mit dem Release der WebSuite.

**Gewünscht (23.10.2026):**

- **modulstack.app ist der technische Unterbau,** auf dem jeder eine eigene App bauen kann. Vor allem
  deckt er **Sicherheit** und **Verbindungen zu anderen Apps** (API, Schlüssel, Webhooks) ab.
- **Ein eigenes Repository für den Core,** mit der ganzen Ordnerstruktur, aber ohne Module. Wer es
  nimmt, kann direkt eine App entwickeln. (**Verworfen am 30.10.2026** – siehe [1.3.9 — Ein Repository](../v1-3-9/index.md))
- **Getrennte Versionen.** Der Core ist bei 1.3 und weit. **WebSuite** ist eine
  Entwicklungsversion und zählt ab **0.8** selbst.
- **Der Core ändert sich selten.** Eine Änderung an WebSuite darf keine neue Core-Version
  auslösen. Was nur WebSuite braucht, steht in einer WebSuite-Schicht. In den Core kommt nur,
  was allgemein Sinn hat, und nur dann gibt es eine neue Core-Version.

## Morgen weiter (Stand 23.10.2026, abends)

**Wo wir stehen:** modulstack.app **1.3.1 (Beta)** auf `main`, WebSuite **0.8.1 (Beta)** in
`products/websuite/product.json`; der eigene Server läuft auf `v1.3.0` (= `v1.3.0-beta.21`). Namen,
„Core“ statt „Kern“, Seite „Über“ mit Links (websuite.io, modulstack.app) sind fertig. Das leere
Repository `websuite-io/modulstack` ist angelegt; `modulstack-core` löscht der Betreiber.

**Als Nächstes, in dieser Reihenfolge** (Stufen unten):

1. ✅ **Bestätigt** (24.10.2026): der Schnitt Core / Core-Erweiterung / WebSuite-Erweiterung
   in der Tabelle [Was wohin](#was-wohin).
2. ✅ **Stufe 1:** Core-Erweiterungen laden — `core/extensions/<name>/` und
   `products/<produkt>/extensions/<name>/`, nach dem Muster der Erweiterungen von Modulen
   (`registry/activation.py` `installed_extensions`, `src/modules.ts`, Schalter, „Aus heißt aus“).
   Erste Probe: **MCP als `core.mcp`** (entschieden am 24.10.2026) — klein, eigenständig, kein Modul
   hängt daran. Die früher gedachte Verbindungsart n8n liegt inzwischen in
   `modules/automationen/extensions/n8n/`.
3. **Stufe 3a** geht jederzeit nebenher: die Doku nach modulstack.app und WebSuite teilen.
4. **Dabei beachten:** Backend und Frontend des Core sollen später **unabhängig** nutzbar sein
   ([1.3.3](../v1-3-3/index.md)) — Core-Erweiterungen deshalb mit getrennt `backend/` und `frontend/`,
   Frontend-Code ruft den Server nur über `core/frontend/api/`.

**Entschieden (23.10.2026):** AGPL, Name modulstack.app, nicht kommerziell — [Veröffentlichen](#veröffentlichen).

**Offen beim Betreiber:** ~~Modul-Repositories in `websuite-<name>` umbenennen (dann stelle ich `module:release` um)~~ — entfällt, die Modul-Repositories werden mit [1.3.9](../v1-3-9/index.md) überflüssig; Satz
„modulstack.app steht unter der AGPL“ in der Kurzfassung der Lizenz (→ „WebSuite (mit modulstack.app)“?).

### Stufe 1, erster Teil: Erweiterungen des Core (24.10.2026)

✅ **Erledigt:** Der Core lädt Erweiterungen aus `core/extensions/<name>/` (`activation.py`:
`read_extensions(None, …)`, `extensions_dir`, Django-App `core.extensions.<name>.backend`, vor den
Modulen), schaltet sie wie die der Module (`state.py`, `/api/modules/core/extensions/<name>/…`,
`describe_core()`, Antwortfeld `core`), Oberfläche unter Einstellungen → Module und Apps
(`ModuleExtensions module="core"`), Frontend über `src/modules.ts`. Neuer Platz `register_urls`
für Adressen außerhalb von `/api`, mit Sperre (`platform/url_gate.py`). Schichtregeln: der Core
importiert nie aus seinen Erweiterungen, sie nur aus dem Core und sich selbst, Module nie aus ihnen.

**MCP ist `core.mcp`:** `core/extensions/mcp/backend/` (`server.py`, `oauth.py`, Vorlage der
Freigabeseite, Tests), `frontend/McpSettings.svelte` am Platz `core.settings.interfaces` in
Einstellungen → Schnittstellen, Texte `core.mcp.*`. Registry der Werkzeuge und Tabellen bleiben
im Core. Test „Aus heißt aus“: `test_mcp.py::test_aus_heisst_aus`.

**Stufe 1, zweiter Teil — Erweiterungen des Produkts** ✅ (24.10.2026):
`products/<p>/extensions/<name>/`, Kennung `<produkt>.<name>`, `scope="product"` in
`ExtensionSpec`, Django-App zuletzt; Pflicht (kein Schalter, `modules.json` schaltet sie nicht ab,
fehlendes Modul aus `depends_on` → Start bricht ab, Produkt und Modul mit gleichem Namen → Start
bricht ab); `/api/modules` meldet sie unter `product`, die Oberfläche zählt sie als an;
Frontend lädt nur die des laufenden Produkts (`productExtensions` in `core/frontend/shell/product.ts`).
Schichtregeln auch für `products/`. Noch keine echte Erweiterung des Produkts — die kommen mit
Stufe 4; eine Probe hat Django geladen (`websuite_probe`) und ist wieder entfernt.

## Core, Erweiterungen, Module

**Entschieden am 23.10.2026** (Vorschlag des Betreibers): Der Core wird gebaut **wie ein Modul** — ein
fester Teil, den alle brauchen, und **Erweiterungen**, die man einschaltet. Alles, was WebSuite
ausmacht, sind ebenfalls Erweiterungen, aber im WebSuite-Repository. Überall gilt damit **ein**
Muster: fester Teil plus wählbare Erweiterungen.

![Core, Erweiterungen, Module](diagrams/1-ebenen.drawio.svg)

| Teil | Was | Wo | Abschaltbar | Version |
|---|---|---|---|---|
| **Core** | was jede App braucht und was schützt: Anmeldung, Konten, Gruppen, Rechte, frische Anmeldung, CSRF, Bremse, Sicherheitsvertrag, Registry, Datenbank-API, Verbindungen (Mechanik, Geheimnisse, geprüfte Abrufe), Shell, Einstellungen, Sprachen, Design, Installer | `core/`, `src/` im Repository `modulstack` | nein | modulstack.app 1.x |
| **Core-Erweiterungen** | allgemein nützlich, aber nicht für jede App: Verbindungsarten (n8n, Nextcloud, ERPNext …), Webhooks nach außen, MCP, API-Schlüssel für Dritte, Anmeldung über OIDC, Updates aus der App, Voll-Sicherung | `core/extensions/<name>/`, Kennung `core.<name>` | ja, unter Einstellungen | mit dem Core |
| **WebSuite-Erweiterungen** | nur WebSuite: Anmeldung über Libre Workspace (Texte, Vorgaben), Marke und Rechtliches, Installation (`get.sh`), Einrichtung | `products/websuite/extensions/<name>/`, Kennung `websuite.<name>` | Pflicht im Produkt | WebSuite 0.8.x |
| **Module** | Funktionen: CRM, Tickets, Kampagnen … mit ihren Erweiterungen | `modules/` | wie heute | je eigene |

**Die Regel, wenn etwas gebraucht wird:**

1. **Nur WebSuite braucht es** → WebSuite-Erweiterung oder Modul.
2. **Viele Apps bräuchten es, aber nicht jede** → Core-Erweiterung.
3. **Jede App braucht es, oder es schützt** → Core. Sicherheit wird nie abschaltbar.
4. **Einer Erweiterung fehlt ein Platz, um es selbst zu tun** → der Core bekommt diesen **Platz**
   (eine Registry-Funktion, einen Steckplatz, eine Einstellung), nicht die Funktion — dafür lohnt
   eine neue Core-Version (hinten weiterzählen, etwa 1.3.2).

So bleibt der Core klein. Er wächst um Plätze; Funktionen kommen als Erweiterungen.

## Was wohin

### Was heute im Core liegt, aber nicht dorthin gehört

Aus der Prüfung des Core vom 23.10.2026: Heute liegt einiges im Core, das nur WebSuite braucht.

| Heute im Core | Gehört | Wohin |
|---|---|---|
| Texte „Mit Libre Workspace anmelden“, „Gruppe aus Libre Workspace“ (`i18n/messages/auth.ts`, `groups.ts`, `modules.ts`, `GroupsSettings.svelte`, `mcp/oauth.py`, `groups_api.py`) | Produkt | ✅ (24.10.2026) `{oidc}` in den Texten, Name aus `product.json` (`oidc.name`); WebSuite setzt „Libre Workspace“ |
| OIDC-Vorgaben (Scopes `groups admin`, Gruppe `admin`, `admin`-Claim) | Core, konfiguriert | ✅ (24.10.2026) aus `product.json` (`oidc.scopes`, `oidc.admin_group`), Umgebung geht vor; ohne Angabe `openid profile email` |
| Lizenz- und Markentexte mit WebSuite (`licenses/TRADEMARKS.md`, `ADDITIONAL-TERMS.md`, `license.ts` „Die Marke WebSuite …“), Quellcode-Link `github.com/websuite-io` | Produkt | 🚧 Mechanik ✅ (24.10.2026): `legal` in `product.json` nennt Quellcode-Link und Dateien, der Core liefert nur diese und AGPL/`COPYRIGHT.md` aus. Offen (Stufe 4, mit dem Betreiber): der Punkt „Die Marke WebSuite“ in `license.ts` und der Ort der Dateien in `licenses/` |
| `SESSION_ONLY` mit festem `/api/libreworkspace` (`platform/access.py`) | Core, als Platz | ✅ `register_router(…, session_only=True)` (24.10.2026) |
| Paketname `websuite-prebuilt.tar.gz` (`release.mjs`, `update.sh`), Release-Version aus `core/core.json` | Produkt | Name und Version aus `product.json` |
| `get.sh`, LW-Sonderfälle in `auto-updates.sh` | Produkt | `products/websuite/deploy/` |
| Voll-Sicherung: Dateiname `websuite-…`, Zeile „Libre Workspace“ im Vergleich | Core, konfiguriert | Name aus dem Produkt; Zeilen für Libre Workspace über einen Platz |
| `mkdocs.yml` (Navigation aller Module, Marke), Doku der Module | Produkt | Core-Doku im Core, WebSuite-Doku im WebSuite-Repository |
| Store-Link fest in `ModuleManager.svelte` (`find('store')`), „Neu in …“ verlinkt das Modul `doku` | Core, als Platz | ✅ (24.10.2026) Merkmale der Registry: `appStore` und neu `docsViewer` |
| Texte über Skript, CRM, n8n in Core-Texten (`api.ts`, `backup.ts`, `looks.ts`) | Produkt | allgemeine Core-Texte, Beispiele aus WebSuite-Erweiterungen |

„Produkt“ heißt in dieser Tabelle: eine **WebSuite-Erweiterung**.

### Ein Modul setzt eine Core-Erweiterung voraus (25.10.2026)

✅ **Erledigt:** `depends_on` in `module.json` und `extension.json` darf eine Core-Erweiterung nennen
(`core.webhooks`). Da ist sie, wenn ihr Ordner unter `core/extensions/` liegt (Laden, Installer);
ist sie aus, ruht, wer sie nennt (`is_enabled`), und der Schalter sagt „braucht core.webhooks“.
Ausschalten geht erst, wenn nichts Eingeschaltetes sie mehr nennt — wie bei Modulen. Importiert
wird aus ihr nie: was Module von ihr brauchen (Abonnements anlegen), bleibt im Core. Erste
Nutzer: `automationen.n8n` und `automationen.activepieces` brauchen `core.webhooks`; eigene Regeln
von Automationen (Mail, Webhook, Werkzeug) laufen ohne sie.

### Verbindungsarten bleiben bei den Modulen (25.10.2026)

Geprüft am 25.10.2026: Der Core bringt **keine** Verbindungsart mit. n8n und Activepieces
(Automationen), Nextcloud (`tickets.nextcloud_deck`), Frappe Helpdesk, Frappe CRM, NocoDB, ERPNext,
Umami und Vaultwarden melden ihre Art selbst an (`register_connection_kind`; braucht ein zweites Modul
dieselbe Art, hängt es sich mit `also` an). Im Core steht nur die Mechanik — Geheimnisse,
geprüfte Abrufe, Einstellungen → Verbindungen. Eigene Erweiterungen `core.n8n`, `core.nextcloud` …
holten diese Arten erst in den Core und ließen ihn um WebSuite-Dinge wachsen; das widerspräche dem
Ziel „der Core ändert sich selten“. **Abweichung von der Tabelle unten, bitte bestätigen (Betreiber):**
Eine Art wird erst dann Core-Erweiterung, wenn eine zweite App außer WebSuite sie braucht.

### Core oder Core-Erweiterung (bestätigt am 24.10.2026)

| Bleibt Core | Wird Core-Erweiterung | Warum |
|---|---|---|
| Anmeldung mit Passwort, Konten, Gruppen, Rechte, Freigabe je Modul | Anmeldung über OIDC (`core.oidc`) | ohne Anmeldung keine App; einen fremden Anbieter braucht nicht jede |
| frische Anmeldung, CSRF, Bremse, Sicherheitsvertrag, Härtung | — | Sicherheit ist nie abschaltbar |
| Verbindungen: Mechanik, Geheimnisse, geprüfte Abrufe | je Dienst eine Verbindungsart (`core.n8n`, `core.nextcloud`, `core.erpnext` …) | die Mechanik schützt; welche Dienste, entscheidet die App |
| Ereignisse innerhalb der App, Zeitpläne | Webhooks nach außen (`core.webhooks`), MCP (`core.mcp`), API-Schlüssel für Dritte (`core.api_keys` — Kennungen ohne Bindestrich) | Module brauchen Ereignisse und Zeitpläne; nach außen öffnen ist eine Wahl |
| Installer (Paket hochladen), Sicherung je Konto | Updates aus der App (`core.updates`), Voll-Sicherung (`core.fullbackup`) | brauchen einen eingerichteten Server |
| Shell, Fenster, Einstellungen, Sprachen, Design, Datenbank-API, Registry | — | der Rahmen jeder App |

## Erweiterungen des Core und von WebSuite laden

Heute lädt der Core nur Erweiterungen von **Modulen** (`modules/<modul>/extensions/<name>/`,
Kennung `<modul>.<name>`, `extension.json`, Backend als Django-App, Frontend über
`extension.ts`, Schalter in den Einstellungen des Moduls, Test „Aus heißt aus“). Dasselbe kommt für:

| Ort | Kennung | Geschaltet unter | Pflicht |
|---|---|---|---|
| `core/extensions/<name>/` | `core.<name>` | Einstellungen → Erweiterungen (neu) | nein |
| `products/<produkt>/extensions/<name>/` | `<produkt>.<name>` | nicht schaltbar | ja, gehört zum Produkt |

Neue Plätze im Core, damit Erweiterungen alles selbst tun können, was heute im Core fest steht:

| Platz | Wofür |
|---|---|
| Texte **überschreiben** (`messages` einer Erweiterung gewinnt über den Core) | „Mit Libre Workspace anmelden“ statt „Mit OIDC anmelden“ |
| `product.json` → `oidc`: Name des Anbieters, Gruppen, Admin-Regel | Vorgaben der Anmeldung |
| `product.json` → `legal`: Markentexte, Zusatzbedingungen, Quellcode-Link | Rechtliches, Über |
| `product.json` → `release`: Paketname, Repository der Updates | Releases und Updates (Version und `homepage` gibt es schon) |
| `register_router(…, session_only=True)` | statt `/api/libreworkspace` fest in `access.py` |
| Steckplatz für die Doku | „Neu in …“ ohne festes Modul `doku` |

Die Schichtprüfung (`check-layers.mjs`) kennt die Ebene `products` schon: Core und Module importieren
nie daraus; Erweiterungen importieren aus dem Core und dem `public/` von Modulen, nie umgekehrt.

## Zwei Repositories, zwei Versionen

**Verworfen am 30.10.2026** – siehe [1.3.9 — Ein Repository](../v1-3-9/index.md). Getrennt gezählt werden die Versionen weiter (Core in `core/core.json`, WebSuite in
`product.json`); `core.lock`, `core:check`, `core:update` und das Core-Repository entfallen.

![Zwei Repositories, zwei Versionen](diagrams/2-repositories.drawio.svg)

- **`websuite-io/modulstack`** (neu, öffentlich): der Core mit seinem Verlauf und den Tags
  `v1.x`, leere `modules/`, `products/starter/` (ein Produkt ohne Module), Core-Doku. Eine
  **Vorlage**: Wer eine App bauen will, klont sie und legt `products/<seine-app>/` und
  `modules/` an.
- **`websuite-io/websuite`**: WebSuite. Darin stehen die **Core-Dateien genau im Stand eines
  Core-Tags** (`core.lock`), dazu `products/websuite/` und `modules/`. Entwickelt wird wie heute in
  einem Baum; nur die Core-Dateien fasst man hier nicht an.

**Werkzeug** (im Core, damit es jede App hat):

| Befehl | Was |
|---|---|
| `npm run core:check` | Sind die Core-Dateien genau die aus `core.lock`? Läuft in `npm run check` (Warnung) und vor jedem Release (Abbruch). |
| `npm run core:update 1.3.2` | Core-Dateien auf einen Tag setzen, `core.lock` schreiben. |
| `npm run core:update --from ../modulstack` | beim Entwickeln am Core: den lokalen Core-Stand übernehmen; `core.lock` sagt „lokal“, ein Release geht dann nicht. |

**Am Core arbeiten** heißt: im Core-Repository (`modulstack/` neben `websuite/`), dort testen
(ohne Module, mit dem Starter-Produkt und Test-Modulen), freigeben. WebSuite übernimmt es mit
`core:update`.

**Versionen:** Der Core zählt in `core/core.json` weiter (1.3.0 → 1.3.2). WebSuite zählt in
`products/websuite/product.json` (`"version": "0.8.0"`, `"core": ">=1.3.2,<2"`). Releases von WebSuite
sind `v0.8.0-beta.N` im WebSuite-Repository. Einstellungen → Über zeigt „WebSuite 0.8.0“, die
technischen Details „Core: modulstack.app 1.3.2“.

## Die Doku

✅ **Erledigt** (25.10.2026): Wem eine Seite gehört, entscheidet ihr Ordner — `docs/websuite/` und
`docs/module/` gehören WebSuite, alles andere modulstack.app. Neuer Reiter **WebSuite** mit
Überblick, *WebSuite installieren* (der Abschnitt „Neben Libre Workspace“ aus `backend/betrieb.md`),
*Anmeldung über Libre Workspace* (aus `backend/anmeldung.md`, das nun *Anmeldung über OIDC* heißt),
*Marke WebSuite* (aus `frontend/marke.md`) und *Beta auf dem Mac* (von `backend/beta.md`). Neu im
Core: *Erweiterungen des Core* (`backend/erweiterungen.md`) mit allen Plätzen. `mkdocs.core.yml`
baut nur modulstack.app (ohne `websuite/` und `module/`, streng grün); ihre Navigation prüft
`core/tools/test_mkdocs_core.py`. Statt Frontend und Backend je zu teilen, bekam WebSuite einen
eigenen Reiter — so zeigen Frontend und Backend nur Seiten des Core, wie später auf modulstack.app.

**Gewünscht (23.10.2026), die Aufteilung je Repository verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md):** die Doku bleibt in einem
Repository, geteilt nach Ordnern (`mkdocs.core.yml` für modulstack.app). Was sich um modulstack.app dreht, steht **im Repository von modulstack.app** —
wer den Core nimmt, bekommt seine Doku mit. Die Doku von WebSuite steht im WebSuite-Repository.

| Doku | Repository | Heute unter `docs/` |
|---|---|---|
| Konzept, White Paper, Architektur, Ordnerstruktur, Namen, „Diese Doku“, Befehle | **modulstack.app** | `index.md`, `konzept/`, `architektur*`, `ordnerstruktur.md`, `namen.md`, `doku.md`, `befehle.md` |
| Frontend und Backend des Core: Technik, Entwicklung, Sicherheit, Verbindungen, Sicherung, Updates | **modulstack.app** | `frontend/`, `backend/` (ohne die WebSuite-Teile unten) |
| Roadmap des Core (1.0 … 1.3.2, bekannte Fehler) | **modulstack.app** | `roadmap/` |
| Module: was sie tun, ihre Roadmaps | **WebSuite** | `module/` |
| WebSuite selbst: Installation mit `get.sh` neben Libre Workspace, Einrichtung, Marke, Roadmap von WebSuite (0.8 …) | **WebSuite** | heute verteilt (`backend/betrieb.md` „WebSuite installieren“, `frontend/marke.md`, Teile von `roadmap/v1-3/`) → neu `websuite/` |

**Frontend und Backend** (gewünscht am 23.10.2026): beide Teile der Doku trennen, was modulstack.app
mitbringt, und was WebSuite selbst baut — in der Navigation als „modulstack.app“ und „WebSuite“, im
Repository je beim Eigentümer:

| Seite heute | modulstack.app | WebSuite |
|---|---|---|
| `frontend/index`, `entwicklung`, `design`, `designrichtlinie`, `sprachen`, `module` (anmelden), `datentabelle` | ganz | — |
| `frontend/marke.md` | wie eine App ihre Marke setzt (`brand` in `product.json`, Farbe, Logo, `src/env.ts`) | die Marke WebSuite: Logo, `#0077ED`, websuite.io |
| `backend/index`, `entwicklung`, `registry`, `datenmodell`, `schnittstellen`, `ereignisse`, `zeitplaene`, `verbindungen`, `einstellungen-und-sicherung`, `fehler-melden`, `portal-konten`, `module-verwalten` | ganz (Beispiele mit WebSuite-Modulen bleiben als Beispiele) | — |
| `backend/anmeldung.md` | Anmeldung über OIDC mit jedem Anbieter, frische Anmeldung, Gruppen und Admin-Regel | Anmeldung über Libre Workspace: Client anlegen, Texte, Popup |
| `backend/betrieb.md` | `install.sh`, `modulstack-update`, Kanäle, Härtung, Sicherung | „WebSuite installieren“: `get.sh`, Libre Workspace, Subdomain, Erweiterung |
| `backend/beta.md` (Beta auf dem Mac) | — | WebSuite (entfällt mit den Update-Kanälen) |
| neu: Erweiterungen (Core und WebSuite) | wie Erweiterungen geladen werden und Plätze füllen | was WebSuite füllt: Texte, Einrichtung, Libre Workspace, Rechtliches |

- **Zwei Doku-Seiten:** modulstack.app zeigt nur die Doku von modulstack.app (eigene `mkdocs.yml` im
  modulstack.app-Repository). Die Doku von WebSuite (App „Doku“, websuite.io) zeigt beides: ihre eigenen
  Seiten und, als Teil „modulstack.app“, die Doku des Core — im Stand von `core.lock`, wie der Code.
- **Wem eine Seite gehört, entscheidet ihr Ordner**, wie beim Code: die Seiten von modulstack.app sind
  Core-Dateien und fallen unter `core:check`; WebSuite ändert sie nicht, sondern schreibt in
  `docs/websuite/` und `docs/module/`.
- `mkdocs.yml` gehört dem Produkt (Navigation, Marke); modulstack.app bringt seine eigene mit. Der Hook
  `mkdocs_hooks.py` (Prüfung der Versionen, „Neu in …“) bleibt im Core und gilt für beide.
- Gemischte Seiten werden geteilt — etwa `backend/betrieb.md`: Betrieb von modulstack.app (install.sh,
  modulstack-update) bleibt, „WebSuite installieren“ (get.sh, Libre Workspace) zieht nach
  `websuite/installation.md`.

## Der Server zieht um

**Verworfen am 30.10.2026** – siehe [1.3.9 — Ein Repository](../v1-3-9/index.md): die Tags bleiben im Repository `websuite`, der Updater bleibt, wie er ist.

Heute folgen Server den Tags `v1.x` im Repository `websuite`. Mit `v0.8.0` hielte der Updater
`v1.3.0` für neuer und bliebe stehen. Deshalb:

1. `modulstack-update` vergleicht die **Version des Produkts** (aus `product.json` des Tags), nicht
   mehr den Namen des Tags. Diese Fassung kommt zuerst, noch als Core 1.3.x.
2. Ein einmaliger Umstieg: Steht `v1.x` installiert und gibt es WebSuite-Tags `v0.8.x`, gilt
   `v0.8.x` als Nachfolger.
3. Erst danach ziehen die Tags `v1.x` ins Core-Repository um; im WebSuite-Repository bleiben nur
   die Tags von WebSuite.

Geprüft wird der Umstieg vorher im Container mit systemd, wie die Installation auf Englisch.

## Der Core allein

✅ **Erledigt** (25.10.2026):

- **Vorlage `core/starter/product.json`** — ein Produkt ohne Module, ohne Marke von WebSuite. Sie
  liegt im Core, nicht unter `products/`: ein zweites Produkt dort zwänge jeden Start (Dev-Server,
  Release-Bau, Server) zur Angabe `MODULSTACK_PRODUCT` – das soll der Server bis Stufe 6 nicht
  merken. Beim Trennen (Stufe 8) wird sie im Core-Repository zu `products/starter/`.
  `test_starter.py` lädt sie in einem Baum ohne `modules/`.
- **Geprüft wie im Core-Repository:** eine Kopie nur mit `core/`, `products/starter/`, leerem
  `modules/` — alle 589 Tests des Core grün (`MODULSTACK_PRODUCT=starter`).
- **Was WebSuite prüft, liegt bei WebSuite:** `products/websuite/tests/` (in `testpaths`) — das
  echte Produkt, Rechtliches, Katalog und Ereignisspeicher am CRM, Pflichtmodule, Portal-Konten,
  die Sprache von `get.sh` und den Skripten von Libre Workspace.
- **Sicherheitsvertrag geteilt:** der Core-Test enthält nur Endpunkte des Core; die der Module
  stehen in `products/<produkt>/security_contract.py` und werden mitgeprüft.
- Tests des Core, die ein Modul als Beispiel brauchten (Updates halten an, Webhooks als
  Voraussetzung), nehmen ein erfundenes Modul. Eigene Test-Module unter `core/testing/modules/`
  waren dafür nicht nötig.

- `products/starter/`: Produkt ohne Module. Der Core startet damit (Anmeldung, Einstellungen,
  Sicherung, Verbindungen, API).
- Tests des Core laufen ohne echte Module. Was heute das CRM braucht (`test_data_catalog.py`,
  `test_event_log.py` am Ende, `test_security_contract.py` mit Routen von Modulen,
  `realModules.test.ts`, `test_activation.py` mit dem echten Produkt, `test_lang.py` mit `get.sh`),
  zieht nach WebSuite oder nimmt **Test-Module** des Core (`core/testing/modules/`).
- Der Sicherheitsvertrag bleibt im Core. Jedes Produkt hat dazu seine eigene Liste der offenen
  Routen seiner Module.

## Stufen

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 1 | Erweiterungen des Core und des Produkts laden (`core/extensions/`, `products/<p>/extensions/`), Schalter für `core.*`, „Aus heißt aus“; erste Probe: MCP als `core.mcp` | 2 Tage | ✅ (24.10.2026) |
| 2 | Plätze: Texte überschreiben, `oidc`, `legal`, `release` in `product.json`, `session_only` am Router, Steckplatz Doku | 1½ Tage | ✅ bis auf `release` — das kommt mit Stufe 6/7 (Updater, im Container geprüft) |
| 3 | Core-Erweiterungen herauslösen (Tabelle „Core oder Core-Erweiterung“): OIDC, Webhooks, MCP, API-Schlüssel, Updates, Voll-Sicherung, Verbindungsarten | 2–3 Tage | 🚧 MCP ✅, OIDC ✅ (`core.oidc`, Platz `register_login_provider`), Updates ✅ (`core.updates`; Stand in `platform/update_state.py`), Webhooks ✅ (`core.webhooks`; Ereignisse und Abonnements im Core, `depends_on` darf `core.<name>` nennen), API-Schlüssel ✅ (`core.api_keys`; Platz `register_access_kind`, Liste und Widerrufen im Core), Verbindungsarten ✅ (nichts zu tun, siehe unten); offen: Voll-Sicherung, sobald mehr als das Format gebaut ist |
| 3a | Doku teilen: Seiten von modulstack.app und von WebSuite nach den Tabellen oben, Frontend und Backend je mit Teil „modulstack.app“ und „WebSuite“, gemischte Seiten (`anmeldung`, `betrieb`, `marke`) aufteilen, `mkdocs.yml` für beide | 1 Tag | ✅ (25.10.2026) — Reiter „WebSuite“ (`docs/websuite/`), `mkdocs.core.yml`; siehe [Die Doku](#die-doku) |
| 4 | WebSuite-Erweiterungen: Libre-Workspace-Anmeldung, Marke und Rechtliches, Installation (`get.sh`), Einrichtung — aus dem Core nach `products/websuite/extensions/` | 1½ Tage | 🚧 Rechtliches ✅ (11.11.2026, siehe [Veröffentlichen](#veröffentlichen)); der Rest → [1.3.11](../v1-3-11/index.md) |
| 5 | Core allein: `products/starter/`, Test-Module, Tests ohne echte Module | 1½ Tage | ✅ (25.10.2026) — Vorlage in `core/starter/`, 589 Tests des Core grün ohne `modules/`; siehe [Der Core allein](#der-core-allein) |
| 6 | Updater: Version des Produkts statt Name des Tags, Umstieg von `v1.x`, im Container geprüft | 1 Tag | ✗ verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) |
| 7 | Werkzeug `core:check`, `core:update`, `core.lock`; Release von WebSuite aus `product.json` | 1 Tag | ✗ verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) |
| 8 | Repositories: Core mit Verlauf und Tags `v1.x` nach `websuite-io/modulstack`; im WebSuite-Repository Tags ab `v0.8.0` | ½ Tag | ✗ verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) |
| 9 | Erste Releases: modulstack.app 1.3.2, WebSuite 0.8.0-beta.1; der eigene Server steigt um | ½ Tag | ✗ verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) |
| 10 | [Veröffentlichen](#veröffentlichen): modulstack.app öffentlich, mit geprüftem Verlauf, README, Doku, Sicherheitsweg — seit 8.11.2026 als veröffentlichte Kopie des Core in `websuite-io/modulstack` | 2–3 Tage | ✅ (11.11.2026) — erscheint mit 1.3.2 |

Zusammen etwa **3 Wochen**. Bis Stufe 5 bleibt alles in einem Repository und der Server
merkt nichts; erst Stufen 6–9 ändern, woher er Updates holt.

**Fertig, wenn** (verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md); gilt nur noch ohne Core-Repository und `core.lock`) jemand das Core-Repository klonen, mit `products/starter` starten und eine eigene
App bauen kann, WebSuite mit eigener Version 0.8 auf einem festen Core-Stand läuft, und eine
Änderung an WebSuite keine neue Core-Version braucht.

## Veröffentlichen

**Entschieden am 23.10.2026:**

| Frage | Entscheidung |
|---|---|
| Lizenz | **AGPL 3.0** — wer auf modulstack.app eine App baut und sie weitergibt oder für andere online betreibt, gibt seinen Nutzern den Quellcode, unter derselben Lizenz. Interne Nutzung ohne Angebot an andere verpflichtet zu nichts; mehr erzwingt keine freie Lizenz. |
| Name | **modulstack.app** — als Name des Projekts, gleich der Domain; deutlich unterschieden von Modulstack S.r.l. (Logistikmodule, modulstack.com). Vorher kurz im Register (DPMA, EUIPO) nachsehen. |
| Kommerziell | **nein** — keine Doppellizenz, keine kommerzielle Lizenz. Deshalb keine CLA; Beiträge mit **DCO** (`Signed-off-by`). `COMMERCIAL-LICENSING.md` kommt nicht ins Repository von modulstack.app. |

**Vor dem Umschalten auf öffentlich:**

1. **Verlauf prüfen:** gitleaks über die ganze Geschichte; Schlüssel, Passwörter, Kundendaten, interne
   Notizen, Einzelheiten offener Sicherheitslücken. Findet sich etwas, beginnt der öffentliche
   Verlauf neu bei 1.3.2, der alte bleibt privat.
2. **Sicherheits-Review** und `SECURITY.md`: wie man Lücken meldet.
3. **Einstieg für andere:** README „In 10 Minuten zur eigenen App“ mit `products/starter`,
   `CONTRIBUTING.md` mit DCO, Lizenzdateien ohne WebSuite (AGPL, `COPYRIGHT.md`, Zusätze nach §7 nur
   für Urhebervermerke).
4. **Doku auf modulstack.app** (eigene `mkdocs.yml`, Stufe 3a), Spiegel nach GitHub
   (schreibgeschützt, „Entwicklung auf Forgejo“).

**Betreiber:** Register prüfen, Domain modulstack.app auf die Doku zeigen lassen, Repository auf
öffentlich stellen.

✅ **Erledigt** (11.11.2026), für die Kopie des Core in `websuite-io/modulstack` (`coreEntries` in
`core/tools/release.mjs`):

- **Verlauf:** jede Version ein Commit ohne den Verlauf der Entwicklung; die Freigabe prüft vorher
  verbotene Dateien und private Vermerke (`publicationProblems`, `PRIVATE_MARKERS`).
- **Rechtstexte ohne WebSuite:** `licenses/` und `COPYRIGHT.md` der WebSuite bleiben draußen; die Kopie
  bekommt `core/legal/COPYRIGHT.md` und `core/legal/ADDITIONAL-TERMS.md` (nur 7(b) Vermerke und 7(c)
  Kennzeichnung, ohne Marke). Der Starter nennt diese Zusätze unter `legal.terms`.
- **Lizenzseite nach dem Produkt:** Einstellungen → Über → Rechtliches zeigt nur die Texte, die das Produkt
  unter `legal` nennt, und den Punkt zur Marke nur mit Markenrichtlinie (`BRAND.legal`, `summary.ts`);
  der Text des Punkts nennt `{brand}` statt „WebSuite“.
- **Mitmachen:** `core/CONTRIBUTING.md` wird `CONTRIBUTING.md` – mit DCO (`git commit -s`), ohne CLA.
- **Nur der Code:** keine Workflows (`.forgejo/` bleibt draußen), Actions im Repository aus – geprüft wird vor der Freigabe in `websuite-dev`.
- **Geprüft wie veröffentlicht:** der Baum von `coreEntries` allein – `npm run check`, Vitest, pytest,
  `npm run build` und `npm run docs:build` grün. Behoben dabei: `check-i18n.mjs`, `a11y.mjs`, `reife.mjs`
  und `reife_daten` brachen ohne `modules/` ab.

Offen beim Betreiber: Register (DPMA, EUIPO), Domain modulstack.app auf die Doku, Spiegel nach GitHub.

## Zu klären

- **Schnitt Core / Core-Erweiterung** in der Tabelle oben bestätigen.
- ✅ **Repository** (23.10.2026, verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md)): `websuite-io/modulstack` ist neu angelegt und heißt einfach
  **modulstack.app** — nicht „modulstack.app Core“. `websuite-io/modulstack-core` entfällt (der Betreiber löscht es).
- ✅ Lizenz, Name, nicht kommerziell — entschieden am 23.10.2026, siehe [Veröffentlichen](#veröffentlichen).
- Heißt das Projekt überall „modulstack.app“ (auch unter Über: „Core: modulstack.app 1.3.2“ und
  in der Doku), oder ist modulstack.app der offizielle Name und im Fließtext darf „modulstack.app“
  stehen?
