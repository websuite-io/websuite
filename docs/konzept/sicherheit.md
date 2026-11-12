# Sicherheit

Wie modulstack.app sicher bleibt, während es wächst: wer angreift, welche Bausteine es dafür gibt,
welche Regeln beim Entwerfen gelten und wie oft geprüft wird. Stand: Review vom 21.10.2026
([Core 1.3](../roadmap/v1-3/index.md#sicherheits-review-vom-21102026)). Darunter, als Geschichte,
die Bilder aus 0.7 und was bewusst so ist.

## Grundsatz

**Sicher durch den Entwurf, nicht durch Nacharbeit.** Eine Regel gilt an *einer* Stelle im Core
und für jeden Weg zum selben Ergebnis — API, Import, MCP, Automationen, Webhooks. Die Reviews vom
21.10.2026 fanden fast nur Lücken einer Art: eine Regel, die an einem Weg galt und am zweiten
nicht (Schreibrechte in der API, aber nicht im Import; frische Anmeldung bei Schlüsseln, aber
nicht bei der OAuth-Freigabe). Deshalb:

- **Bausteine des Frameworks zuerst** — Django für Sitzung, CSRF, Passwörter, Transaktionen;
  Svelte für das Escapen. Keine eigene Kryptografie, kein zweites Rechte- oder Token-System.
- **Eine Prüfung je Regel, im Core** — und jeder neue Weg nutzt sie (siehe „Bausteine“).
- **Geheim ist nur, was nie im Code steht.** Der Quelltext ist offen (AGPL); Sicherheit hängt an
  Schlüsseln, Passwörtern und Daten, nie daran, dass niemand den Code kennt.

## Wer greift an

| Wer | Kann heute | Grenze, die hält |
|---|---|---|
| **Jeder im Internet** | Anmeldeseite, Passwort vergessen, Webhook der Kampagnen, `/admin`-Anmeldung | Liste der offenen Endpunkte (Test), CSRF am Login, Bremse gegen Raten, Token/HMAC am Webhook |
| **Portal-Kunde** | eigene Tickets, Anhänge hochladen, Projekte seiner Organisation sehen | Portal-Tür (Erlaubnisliste), Organisation in jeder Abfrage, Dateien nie als Seite der App |
| **Teamkonto** | gemeinsame Daten (CRM, Tickets), eigene Sicherung | Freigabe je Modul, Lese-/Schreibrechte je Spalte — in API *und* Import |
| **Gestohlener Schlüssel** | `/api/db` und Router der Module | nie Konto, Schlüssel, Module, Verbindungen, Webhooks, Server (`SESSION_ONLY`); „nur lesen“ heißt nur GET |
| **Offener Browser eines Admins** | alles, was der Admin darf | frische Anmeldung (15 Minuten) vor Schlüsseln, Modulen, Verbindungen, Webhooks, Automationen, Server, OAuth-Freigabe |
| **Admin** | alles in der App; als root auf dem Server (Libre Workspace) | gewollt — siehe „Was bewusst so ist“ |
| **Übernommener Django-Prozess / Modul aus dem Store** | alles, was der Dienst-Benutzer darf | nie root: Update aus root-eigener Kopie, Skripte schreiben nie als root in seinen Baum |
| **Fremder Dienst** (n8n, Anmeldedienst, NocoDB …) | was sein Zugang erlaubt | eigene Schlüssel je Dienst, widerrufbar; OIDC nur mit geprüftem Token |

## Bausteine — nicht neu bauen

| Regel | Baustein | Wo |
|---|---|---|
| Anmelden mit Bremse | Django `authenticate` + `ThrottleBackend`, Tabelle `core_loginthrottle` | `core/backend/accounts/throttle.py` |
| CSRF | Django `csrf_protect`/`ensure_csrf_cookie` (über Ninjas `decorate_view`), Sitzung vor Schlüssel | `accounts/auth_api.py`, `platform/api.py` |
| Frische Anmeldung | `require_recent_login`; frisch nur durch Passwort oder geprüftes `auth_time`. Konten aus Libre Workspace bestätigen im Popup; es endet auf `/bestaetigt` und meldet sich per `BroadcastChannel` mit Kennung je Versuch (nicht `opener` — COOP trennt ihn) — die Nachricht löst nur das erneute Senden aus, frisch macht allein der Callback | `accounts/reauth.py`, `accounts/oidc.py` (`_fail_for`); Dialog `ReauthHost`, `auth/reauthPopup.ts` |
| Zweiter Faktor | TOTP mit Wiederherstellungscodes für lokale Konten, nach jedem ersten Faktor (Passwort, Code per Mail, Anmeldelink); eine Tür meldet jede Sitzung ohne bestandenen Faktor ab; Pflicht je Unternehmen für Portal-Zugänge | `accounts/two_factor.py` ([Portal-Konten](../backend/portal-konten.md#zweiter-faktor)) |
| Geheimnisse, die der Server im Klartext braucht | verschlüsselt mit AES-GCM, Schlüssel aus `SECRET_KEY` und Zweck (`seal`/`unseal`) - erster Nutzer: das TOTP-Geheimnis | `platform/sealed.py` |
| Schlüssel nicht überall | `SESSION_ONLY` (Core), `register_router(…, session_only=True)` (Module, etwa Libre Workspace) | `platform/access.py` (`session_only_paths()`) |
| Rechte je Modul und Spalte | `is_allowed`, `read_rights`, `write_rights`, `missing_write_rights` | `registry/access.py`, `database/db_api.py` |
| Sicherung | nur freigegebene Module, Rechte vor dem Schreiben, kein fremder Autor; ohne Adminrecht keine nur lesbaren Tabellen und `user_id` immer das eigene Konto (`restorable`) | `platform/backup.py` |
| Adressen von Benutzern | `request(public_only=True)` verbindet zur geprüften IP | `core/backend/outbound/client.py` |
| Links aus Daten | `safeHref`/`safeWebUrl` | `core/frontend/design/safeHref.ts` |
| Hochgeladene Dateien | Typ aus dem Inhalt, sichere Endung, `Content-Security-Policy: sandbox`, Caddy übernimmt die Köpfe | `tickets/attachments.py`, `Caddyfile.snippet` |
| Fehlermeldungen | `DataRuleError` für Sätze an Menschen, Datenbankfehler nur ins Protokoll | `database/errors.py` |
| Betrieb | root nur für `/etc`, systemd, Caddy; im Baum des Dienstes `as_user`/`run_logged`; die Dienste ohne sudo und gehärtet (`NoNewPrivileges`, `ProtectSystem=strict`), Wünsche der App nur als Datei, die eine root-Einheit beobachtet | `core/deploy/linux/` |
| Signaturen | was von außen kommt und von selbst wirkt (Katalog des Stores, später Hinweise), nur mit gültiger SSH-Signatur eines Schlüssels aus `core/keys/allowed_signers` | `platform/signatures.py` |

## Regeln beim Entwerfen

Vor jedem neuen Endpunkt, Modul oder Ablauf — dieselben Fragen:

1. **Wer darf das?** Anmeldung, Freigabe des Moduls, Recht, Administrator? Ohne Anmeldung nur mit
   Eintrag in `ANONYMOUS` (`test_security_contract.py`) und Grund. Was ein Konto ohne
   Adminrecht und ohne Rechte erreicht, steht ebenso mit Grund in `TEAM`.
2. **Gibt es einen zweiten Weg zum selben Ergebnis?** Import, MCP-Werkzeug, Automation, Webhook,
   Store — jeder nutzt dieselbe Prüfung, keine Kopie davon.
3. **Ist es heikel?** Schlüssel, Geheimnisse, Code installieren, Daten nach außen leiten, Server
   ändern → `require_recent_login`, und kein Zugang mit Schlüssel (`SESSION_ONLY` im Core, beim Modul
   `register_router(…, session_only=True)`).
4. **Kommt eine Adresse von einem Benutzer?** → `public_only=True`. Ein Link aus Daten →
   `safeHref`. Eine Datei → nie als Seite ausliefern.
5. **Was sieht der Aufrufer im Fehlerfall?** Nur eigene Sätze, nie Datenbank, Pfade oder Stacks.
6. **Läuft etwas als root?** Dann nur auf root-eigenen Pfaden.
7. **Test dazu, der ohne die Prüfung scheitert.** Ein Sicherheitsfix ohne Test ist keiner.
8. **Ist es Rust?** ([Rust im Core](../roadmap/v1-3-10/rust.md)) Kein `unsafe` außer an der Grenze zu
   Python, kein Panic über diese Grenze, Höchstwerte für jede fremde Eingabe, Fuzzing für jeden Parser,
   `cargo deny` und `cargo audit` grün. Fremder Code – auch Rust von Modulen – läuft nur als WASM im
   Sandkasten des Core, mit den Rechten aus `permissions` und mit Grenzen; nie als eingebaute Binärdatei.

## Prüfen

| Wann | Was | Wie |
|---|---|---|
| **Vor jedem Commit** (automatisch, `npm install` schaltet es ein) | Dateien, die nie ins Repository gehören (`.env`, Datenbanken, private Schlüssel, Datenordner, `edition.json`), neue Zeilen mit Merkmalen eines Geheimnisses (private Schlüssel, Tokens, Business-Schlüssel), gitleaks wenn installiert; ein geprüftes Testbeispiel trägt `gitleaks:allow` | `.githooks/pre-commit`, Test `platform/test_commit_hook.py` |
| **Bei jedem `npm run check`** | verbotene Muster (`{@html}`, `innerHTML`, `eval`, `shell=True`, rohe SQL, `verify=False`, `csrf_exempt` …) | `core/tools/check-security.mjs` |
| **Bei jedem `pytest`** | Sicherheitsvertrag: welche Endpunkte offen sind, welche frisch angemeldet, welche nur mit Sitzung; dazu die Regressionstests jedes Funds | `platform/test_security_contract.py`, `test_*` |
| **Vor jedem Release, mindestens monatlich** | bekannte Lücken in npm-, Python- und Rust-Paketen (npm audit, pip-audit, cargo audit/deny, Trivy), Djangos `check --deploy` im Betriebsmodus, Geheimnisse in der ganzen Historie (gitleaks, Pflicht) | `npm run security` |
| **Bei jedem Push, Pull-Request und Tag auf Forgejo** | gitleaks über die ganze Historie, Trivy ab HIGH, verbotene Dateien im Stand | `.forgejo/workflows/sicherheit.yml` |
| **Vor jedem Veröffentlichen eines Docker-Images** | Lücken und Geheimnisse im fertigen Image (Betriebssystem, Python, npm, Caddy) ab HIGH | `npm run security:image` |
| **Vor jedem Release mit neuen Endpunkten, Modulen oder Rechten; sonst vierteljährlich** | Review in vier Bereichen (Anmeldung/Rechte, Server/Dateien/SSRF, Browser, Betrieb/Geheimnisse) — jeder Fund nachgeprüft, mit Regressionstest behoben | lokale Checkliste des Reviews (nicht im Repository) |
| **Nach jedem Ausrollen** | Köpfe am echten Server: Anhang als `application/octet-stream` mit `sandbox`, HSTS an der Hülle | `curl -I`, siehe [Betrieb](../backend/betrieb.md) |
| **Einmal im Jahr oder vor einer großen Veröffentlichung** | Prüfung von außen durch Dritte | Auftrag |

**Geheimnisse und Daten aus dem Repository halten** – drei Ebenen, keine hängt an „daran denken“:
(1) der Haken vor jedem Commit (oben, gebaut 6.11.2026); (2) gitleaks über die ganze Historie und Trivy
über alle Sperrdateien als Pflicht in `npm run security` und vor jedem `npm run release` (auch mit
`--skip-checks`), dazu `npm run security:image` für das Docker-Image (gebaut 7.11.2026); (3) Forgejo Actions
bei jedem Push, Pull-Request und Tag (`.forgejo/workflows/sicherheit.yml`, Runner `bit-tag-docker`, gebaut
7.11.2026) – die einzige Ebene, die sich lokal nicht umgehen lässt (`git commit --no-verify`). Sie greift,
sobald der Workflow gepusht und Actions für das Repository eingeschaltet sind; wirklich zwingend wird sie mit
geschütztem `main` (Änderungen nur über Pull-Requests mit grüner Prüfung). Geprüfte Fehlalarme stehen mit Grund in `.gitleaksignore` und `.trivyignore.yaml`
(dort wo möglich befristet). Das Docker-Image nimmt nur
benannte Ordner (`Containerfile.dockerignore`, Positivliste).

**Berichte mit Einzelheiten zu offenen Lücken gehören nicht ins Repository** — es ist öffentlich.
Sie liegen lokal oder beim Betreiber; ins Repository kommt, was behoben ist, und die Roadmap ohne
Angriffswege. Meldungen von außen kommen nicht über öffentliche Issues, sondern per Mail an
`security@websuite.io` — Ablauf und Fristen in [`SECURITY.md`](../../SECURITY.md).

## Wer darf herein (Stand 0.7)

![Wer darf herein](diagrams/2-wer-darf-herein.drawio.svg)

**Vier Grenzen, auf jeder genau eine Prüfung.** Das ist die Botschaft des Bildes:
nicht, wie viele Mauern es gibt, sondern wie wenige Prüfungen nötig sind, weil es
eine Zugriffsregel und keine Rollen gibt.

Von aussen nach innen: die weite Welt, die angemeldete Sitzung, die eigenen Zeilen,
der Serverprozess, die Maschine. Die äusserste Zone ist heute **leer** — kein
Server, kein Netz. Das ist die einzige Mauer, die wirklich trägt, und sie ist
Zufall, nicht Entwurf.

Drei Dinge gehen den Stapel **nicht** entlang, und sie sind der Grund, warum das
Bild mehr ist als fünf Rechtecke:

- **Das Fenster im Browser** steht neben der Sitzung, nicht darunter. Code, der in
  der Seite läuft — eigener wie fremder —, hat denselben Ursprung und damit
  dieselben Rechte. Wer hier ist, ist drin.
- **Die zweite Tür** führt von aussen direkt in den Serverprozess. Der Admin sieht
  alle Zeilen aller Benutzer; das ist keine Lücke, sondern die Definition der Rolle.
  Aber sie umgeht den ganzen Stapel, und sie hat dieselbe Anmeldung wie alles andere
  (die Versuchsbegrenzung gilt seit dem 21.10.2026 auch dort).
- **Ein roter Pfeil** durchstiess bis 0.7 die Grenze zu den eigenen Zeilen: der
  Sicherungsimport fragte beim Wiederfinden einer Zeile nicht, wem sie gehört. Er ist
  aus dem Bild verschwunden, weil er aus dem Code verschwunden ist — jetzt geht alles
  im Bild durch Türen.

## Was geht hinaus (Stand 0.7)

![Was geht hinaus](diagrams/3-was-geht-hinaus.drawio.svg)

Dieses Bild zeigt als einziges etwas, das **heute, bei jeder Benutzung** wirklich
passiert. Alles im vorigen Bild ist hypothetisch, solange es ein Konto und kein Netz
gibt; hier nicht.

**Das Haus ist auffällig sauber.** Keine einzige fremde Adresse im eigenen
Quelltext, keine Fremdschriften, kein Auslieferungsnetz in der Startseite, keine
Messung, keine Rückmeldung, kein Absturzbericht, kein Netzzugriff im Server — dort
ist nicht einmal ein Werkzeug dafür vorhanden. Kein Schlüssel und kein Skripttext im
Browser-Speicher. Keine Darstellung von fremdem HTML. Das ist selten und gehört
genannt, bevor nebenan steht, was fehlt.

**Und die Fenster stehen offen.** Fünf Abflüsse, alle vom Browser aus, keiner vom
Server:

| Was fliesst | Sagt die App es? |
|---|---|
| Rohaudio der eigenen Stimme, bei jeder Übung mit Erkennung | **Ja, seit 0.7.** Die Vorgabe bleibt „automatisch" — in Chrome heisst das: zum Hersteller —, aber jede Wahl sagt jetzt, wohin das Audio geht, und sie gilt auf allen drei Übungsseiten. Bis dahin trug nur die *Alternative* den Satz „verlässt den Rechner nicht". |
| Skripttext, beim Vorlesen eines Einwands mit einer Netzstimme | **Nein.** |
| Modell und Rechenlaufzeit der lokalen Erkennung, beim ersten Start | **Halb.** Die Zusage gilt fürs Audio und stimmt. Nicht gesagt: der Weg dorthin führt über zwei fremde Hosts, und Selbsthosten ist durch eine Einstellung verbaut. |
| Was eine Adresse im freien Gestaltungs-CSS anfordert | **Nein.** Zweimal eingehängt, einmal vor der Anmeldung. |

Vier von fünf sind **Vorgaben, keine Entscheidungen**. Der teuerste davon, das Audio,
war zugleich der billigste zu schliessen: entschieden ist, dass „automatisch" die Vorgabe
bleibt und den Satz trägt, der vorher nur bei der Alternative stand.

## Was damals nicht trug

Sortiert nach **Wirkung heute**, nicht nach Dramatik. Die ausführliche Fassung mit
Aufwand und Reihenfolge steht in der [Roadmap für 0.7](../roadmap/v0-7/sicherheit.md).

**Passiert täglich — Abfluss an Dritte.** Die vier Posten aus dem Bild oben. Sie
sind die einzigen, die keinen künftigen Tag abwarten.

**Möglich — Selbstschaden.**

- **Waisen-Dateien** — seit 0.7 erledigt. Bis dahin liess das Löschen eines Skripts
  oder Abschnitts die Mitschnitte liegen, während die Oberfläche „dauerhaft entfernt"
  sagte. Jetzt geht jede Datei mit ihrer Zeile, auch über eine Kaskade, und erst nach
  dem Commit — ein abgebrochener Import lässt die Dateien stehen.
- **Keine Begrenzung** — seit 0.7 erledigt: Ergebnismengen haben eine Obergrenze, die
  laut scheitert statt still abzuschneiden, und Ändern oder Löschen ohne Filter wird
  abgelehnt.
- **Ungeprüfte Sicherungsdateien** — seit 0.7 erledigt: die Archivprüfungen gegen
  Pfadausbruch, Symlinks und ZIP-Bomben, die vorher nur am Tor für Plugins hingen,
  prüfen auch jede hochgeladene Sicherung.

**Heute unerreichbar — Fremdzugriff am Tag X.**

- **Der fehlende Betriebsstand** — seit dem Betrieb (Core 1.3) erledigt: im Betriebsmodus
  startet Django nur mit eigenem Schlüssel, HTTPS-Adresse und sicheren Cookies.
- **Keine Versuchsbegrenzung** — seit dem Review vom 21.10.2026 erledigt: Fehlversuche je
  Konto und Adresse werden gebremst, überall, wo Django ein Passwort prüft.

!!! note "Review vom 21.10.2026"

    Dieses Bild stammt aus der Zeit vor dem Server. Seitdem sind Kunden (Portal), Anmeldung über
    Libre Workspace, Schlüssel und MCP, Webhooks, Verbindungen nach aussen und die Verwaltung des
    Servers als root dazugekommen. Ein Review der ganzen App hat die Mauern dafür nachgezogen:
    hochgeladene Dateien laufen nie als Seite der App, die Sicherung achtet die Freigaben der
    Module, heikle Aktionen verlangen eine frische Anmeldung, Links aus Daten sind nur Web-, Mail-
    oder Telefonadressen, Adressen von Benutzern erreichen nie das interne Netz. Was behoben ist
    und was noch entschieden werden muss: [Core 1.3](../roadmap/v1-3/index.md#sicherheits-review-vom-21102026).

!!! warning "Der Tag X"

    Diese Posten sind heute nicht harmlos, weil sie behoben wären, sondern wegen zweier
    Tatsachen: es gibt genau ein Konto, und es gibt kein Netz. **Beide enden am selben
    Tag** — der Server bringt das Netz, und ein Server ohne zweites Konto hat keinen
    Zweck. Der Betriebsstand ist deshalb kein Posten auf einer Liste, sondern die
    Voraussetzung dafür, dass dieser Tag kommen darf. Der zweite solche Posten, der
    Sicherungsimport, ist seit 0.7 erledigt.

## Was bewusst so ist

Entwurfsgrenzen, nicht Mängel. Diese Trennung ist der Zweck des Abschnitts — ohne
sie „behebt" irgendwann jemand den Zuschnitt und hält es für Fortschritt.

- **Keine eigenen Rechtesysteme der Module.** Drei Regeln: Eigentum; für Tabellen, die ein Modul
  ausdrücklich `shared` anmeldet (das CRM), gemeinsam für alle angemeldeten Konten; und seit Core 1.3.8
  **Teilen mit Gruppen** für Tabellen, die ein Modul `sharable` anmeldet (`database/sharing.py`, `core.Share` –
  Skripte, Kurse in Learn). Dazu Rechte über Gruppen (`register_right`). Ein Modul baut keine eigenen Freigaben.
- **Keine Selbstregistrierung.** Konten legt der Admin an.
- **Öffentliche Endpunkte nur mit Erklärung.** Ein Modul kann Endpunkte ohne Anmeldung
  öffnen, etwa für die Einrichtung, aber nur mit der Berechtigung `public` in
  `module.json`. Fehlt sie, startet der Server nicht. CSRF prüft dann die Tür
  ([Seiten ohne Anmeldung](../backend/registry.md#seiten-ohne-anmeldung)), was darüber
  hinaus geprüft wird, das Modul.
- **Der Admin sieht alles.** Das ist die Rolle, nicht ein Riss. Auf einem Server mit Libre
  Workspace ist er zudem root (Apps, Aufgaben, Sicherungen) — deshalb die frische Anmeldung vor
  allem, was dorthin schreibt, und kein Schlüssel, der es erreicht.
- **Ein Plugin bekommt alles.** Sein Servercode läuft mit den Rechten des
  Serverprozesses, sein JavaScript im Fenster läuft mit der vollen Sitzung. Die
  Berechtigungsliste, die ein Plugin erklärt, wird nirgends durchgesetzt — sie ist
  eine Erklärung, keine Schranke. **Ein Plugin zu installieren ist eine
  Vertrauensentscheidung, keine technisch abgesicherte Sandbox.** Wer das ändern
  will, ändert nicht eine Prüfung, sondern den Entwurf.
