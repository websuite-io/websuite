# Update-Kanäle: Alpha, Business, Community

**Stand:** Plan vom 20. Oktober 2026. Gehört zu [Core 1.3](index.md). Braucht die
öffentlichen Repositories ([Veröffentlichen](repositories.md#veröffentlichen)) und den
Actions-Runner.

> **Umbenannt am 6.11.2026:** Aus **Beta** wird **Business**, aus **Release** wird **Community**; die
> Kanäle sind jetzt zugleich die Ausgaben (Business-Edition, Community-Edition), siehe
> [Business und Community](#business-und-community-entschieden-6112026). Wo unten noch „Beta“ und
> „Release“ steht, ist der Stand vom 20./22.10.2026 gemeint; der Aufbau gilt unverändert.

**Gewünscht:** Statt der Beta auf dem Mac (`websuite-produktiv/`, `prod.sh`) läuft die
WebSuite auf dem eigenen Server. Jede Installation wählt einen von drei Kanälen — bei der
Installation oder später in den Einstellungen — und kann zwischen ihnen wechseln. Ist ein
Stand gut, wird er mit einem Befehl zur Beta, später zum Release.

## Die drei Kanäle

| Kanal | Was darin ist | Woher | Für wen |
|---|---|---|---|
| **Alpha** | jeder Stand von `main`, der Prüfungen und Tests besteht | Zweig `main`, Paket je Push | Entwicklung, zum Ausprobieren am selben Tag |
| **Beta** | was freigegeben ist: „der ist gut“ | Tag `v1.3.0-beta.1`, `-beta.2` … | der eigene Server, mutige Kunden |
| **Release** | eine Beta, die ohne Fehler lief | Tag `v1.3.0` | alle Kunden, Vorgabe bei der Installation |

Freigeben ist ein Befehl im Entwicklungsordner:

| Befehl | Was |
|---|---|
| `npm run release beta` | Version aus `core/core.json` prüfen, Tag `vX.Y.Z-beta.N` setzen, pushen |
| `npm run release stable` | den letzten Beta-Tag ohne Änderung als `vX.Y.Z` taggen, pushen |

Bei jedem Push auf `main` und jedem Tag baut eine Forgejo-Action Prüfungen, Tests, Oberfläche
und Doku und hängt das fertige Paket an (Alpha: ein gleitendes Release `alpha`, sonst das
Release des Tags). **Gebaut wird nie auf dem Server** (für den Core; Module baut der Server seit dem Plan [Einzel-Updates](../v1-3-2/einzel-updates.md) vom 22.10.2026 neu) — dort reichte der Speicher schon im
Probelauf nicht; das Paket ist das, was heute `--prebuilt` mitgibt.

## Vier Stränge (entschieden 7.11.2026)

Ersetzt die drei Kanäle unten: Alpha wird **rein intern**, die Testserver der Kunden bekommen **Beta**.

| Strang | Tag | Für wen | Freigeben am Mac |
|---|---|---|---|
| **Alpha** | `vX.Y.Z-alpha.N` | nur intern (eigene Server, aus dem Repository, nie über den Lizenzserver); in der App nur wählbar, wenn bei der Installation gewählt | `npm run release -- alpha --push` – nur vor der ersten Beta der Version |
| **Beta** | `vX.Y.Z-beta.N` | der **Testserver** eines Business-Kunden (Rolle Test), über den Lizenzserver; Image `websuite:beta` in der privaten Registry | `npm run release -- beta --push` |
| **Business** | `vX.Y.Z` | alle Business-Kunden, **sofort**; Image `websuite:latest` in der privaten Registry | `npm run release -- business --push` – die letzte Beta wird ohne Änderung `vX.Y.Z` |
| **Community** | `vX.Y.Z` | alle, **14 Tage nach Business**, im öffentlichen Repository; Image `websuite-io/websuite:latest` | `npm run release -- community --push` – verweigert vor Ablauf der 14 Tage |

Business und Community haben denselben Tag; Community bekommt ihn erst, wenn er ins öffentliche Repository
kommt. Ein Kanal enthält seine Stufe und alle stabileren (`channels.py`, `channels.rs`): Beta nimmt auch
`vX.Y.Z`. Der alte Name `release` heißt Community; `beta` ist wieder der Kanal Beta. `npm run release stable`
gibt es nicht mehr. Wo unten „Business“ für die Beta-Tags steht, ist der Stand vom 6./7.11.2026 gemeint.

## Business und Community (entschieden 6.11.2026)

Gewünscht: ein schnellerer Weg für Funktions- und Sicherheitsupdates, nur für zahlende Kunden. Es
bleiben **drei Kanäle**, ein vierter ist nicht nötig.

| Kanal | Heißt vorher | Für wen | Wann kommt ein Stand dorthin |
|---|---|---|---|
| **Alpha** (dev) | Alpha | Entwicklung und der **Testserver** von Business-Kunden (Rolle Test, [Editionen](editionen.md#produktionsserver-und-testserver)); sonst nicht in der Kanalauswahl | jeder Stand von `main`, der die Prüfungen besteht |
| **Business** | Beta | Business-Edition (zahlende Kunden): neue Funktionen und Fixes **zuerst** | sobald ein Stand freigegeben ist: `npm run release business` (Tag `vX.Y.Z-business.N`) |
| **Community** | Release | Community-Edition (kostenlos), Vorgabe bei der Installation | wenn ein Business-Stand **14 Tage** lief (`release stable` verweigert früher): `npm run release stable` (Tag `vX.Y.Z`) |

- **Alle Updates kommen 14 Tage später zur Community** (entschieden 6.11.2026): neue Funktionen,
  Fixes **und Sicherheitsupdates**. Erst Business, nach **14 Tagen** Community. Die Doku und die
  Software sagen das offen, damit niemand es erst im Ernstfall merkt; wer keinen Schlüssel einträgt,
  bekommt die Warnung aus [Editionen](editionen.md#warnung-ohne-schlüssel). **Ohne Ausnahme:** auch bei einer kritischen Lücke gilt die Frist (6.11.2026).
- **Der Vorsprung von Business ist Tempo, nicht Reife:** wer zahlt, bekommt neue Stände früher und
  trägt dafür das Risiko eines Stands, der noch keine 14 Tage lief. Darum gibt es den Rückweg mit
  der Sicherung vor jedem Update (✅) und im Business-Kanal die Meldung „Stand X ist neu –
  Änderungen“ (das Fenster „Neu in …“).
- **Die Namen stehen für die Edition**, nicht für die Reife. „Beta“ bleibt allein das
  Reife-Etikett eines **Moduls** (`stage` in `module.json`, im Store sichtbar) und hat mit dem Kanal
  nichts mehr zu tun.
- **Abzeichen in der Kopfzeile:** heute zeigt die App „Beta“ neben dem Logo, wenn der Kanal `beta`
  ist (`WEBSUITE_CHANNEL`). Im Kanal Business entfällt es; Alpha zeigt „Alpha“.
- **Bestehende Installationen:** `DATA_DIR/channel` mit `beta` wird beim nächsten Update zu
  `business`, `release` zu `community`; `--channel beta|release` bleibt als Alias gültig.
- **Zugang zu Business:** ausgeführt in [Editionen](editionen.md) (Anzeige, Schlüssel bei der Installation, Warnung ohne Schlüssel, Business-Support). Code und Pakete liegen in öffentlichen Repositories unter AGPL, ein Kanal
  allein hält niemanden ab. Der Zugang zu den Business-Paketen braucht deshalb einen
  **Lizenzschlüssel** der Business-Edition, den der Update-Dienst beim Laden mitschickt (Pakete im
  privaten Verzeichnis, Prüfung am Forgejo-Token oder einem eigenen Endpunkt). Ohne gültigen
  Schlüssel fällt ein Server auf Community zurück und sagt es in Einstellungen → Updates.
  **Offen:** wo der Schlüssel geprüft wird und wie er ausgestellt wird (hängt an der Lizenz
  der Business-Edition, zu der es noch keine Seite gibt).

## Öffentlich nur Community (entschieden 7.11.2026)

Öffentlich ist nur, was Community bekommt – also jede Version erst 14 Tage nach Business, mit ihrem
Verlauf. Entwicklung und Business bleiben privat.

| Wo | Sichtbar | Was darin ist |
|---|---|---|
| das Entwicklungs-Repository | privat | Entwicklung: `main`, alle Tags (Alpha, Business, Community), Releases mit Paketen; Schutz von `main` mit der Prüfung „sicherheit“ |
| `websuite-io/websuite` | **öffentlich** | nur Community: **ein Commit je Release** („WebSuite vX.Y.Z“, der Stand des Tags auf dem vorigen), der Tag, das Release mit Paket und das Image `websuite:<version>`/`latest`. Den Verlauf der Entwicklung sieht man dort nicht. Leer bis zum ersten Community-Release nach dem 7.11.2026 |
| das Repository des Business-Core | privat | der **Business-Core** (8.11.2026): derselbe Core allein wie unten, aber **sofort** mit jeder Business-Version – für Business-Kunden und Partner, die darauf eigene Apps bauen |
| `websuite-io/modulstack` | **öffentlich** | der **Community-Core** (modulstack.app, entschieden 8.11.2026): mit jeder Community-Version derselbe Stand ohne `modules/`, `products/websuite/`, `docs/module/`, `docs/websuite/`, mit dem Starter als `products/starter/` und der README aus `core/README.md` – ein Commit je Version, der Tag; kein Paket, kein Image. Wer eine eigene App bauen will, nimmt dieses |

- **Bereinigt** am 7.11.2026 vor dem Umzug: der Verlauf ohne lokale Werkzeug- und Betriebsdateien,
  alte Datenbanken, `.env` und Build-Ausgaben, mit einem Autor; der Stand selbst unverändert.
- **Pakete sind so sichtbar wie ihre Organisation**, nicht wie ihr Repository: alles in der Registry
  von `websuite-io` ist öffentlich. Dorthin kommen nur Community-Images; die alten Images (Beta) sind
  gelöscht.
- **`npm run release stable`** (Community) prüft vor dem Veröffentlichen: 14 Tage seit der Beta (ohne
  Ausnahme), keine Datei, die der Haken vor dem Commit verbietet, und kein Satz, der den Stand als nicht
  öffentlich kennzeichnet. Ein Stand von vor der Bereinigung (etwa v1.3.1-beta.3) wird so abgelehnt;
  das erste öffentliche Release kommt aus einer neuen Beta. Tests: `core/tools/release.test.ts`.
- **Einzige Ausnahme von den 14 Tagen** (entschieden 7.11.2026): das **erste** öffentliche Release, solange
  `websuite` leer ist – der Start der Community-Edition (v1.3.1). Ab dem zweiten gilt die Frist ohne
  Ausnahme; einen Schalter dafür gibt es nicht.
- **Pull-Requests aus Forks** laufen auf dem Runner erst nach Freigabe (Vorgabe von Forgejo) und ohne
  Geheimnisse. Workflows mit `pull_request_target` gibt es nicht.

| Punkt | Status |
|---|---|
| Kanalnamen `alpha`, `business`, `community` in `channels.py` (und `channels.rs`, Programm des Update-Dienstes), `install.sh`, `update.sh`, `release.mjs` (`business`, `stable`), Aliase für `beta` und `release` | ✅ (7.11.2026): `channels.py`/`channels.rs` mit `channel_name` und `ALIASES`, Stufe im Tag bleibt (`-beta.N`); Module im Store behalten ihre Stufe (`stage_for`) |
| Migration der Einstellung `DATA_DIR/channel` und des Tags (`-beta.N` bleibt lesbar) | ✅ (7.11.2026): keine Datei wird umgeschrieben – alte Namen in `update.json`, `--channel` und der Einstellungsdatei gelten als Aliase; der Kanal für Updates steht neu in `MODULSTACK_UPDATE_CHANNEL`, `MODULSTACK_CHANNEL` ist nur noch das Abzeichen (nur Alpha) |
| Kopfzeile: Abzeichen je Kanal (Business ohne „Beta“), Texte in den Einstellungen → Updates | ✅ (7.11.2026): Business ohne „Beta“ und ohne Warnung auf der Anmeldeseite, Alpha mit Abzeichen; Einstellungen → Updates zeigt „Business“ und „Community“ |
| Lizenzschlüssel für Business, Prüfung beim Laden der Pakete, Rückfall auf Community | ✅ (7.11.2026) – [Editionen](editionen.md): Prüfung beim Lizenzserver, Update-Dienst lädt Business nur mit gültigem Schlüssel, 30 Tage Kulanz, dann Community |
| Doku: Beta auf dem Mac und `docs/websuite/` auf die neuen Namen | ✅ (7.11.2026): [Editionen](../../websuite/editionen.md) mit den neuen Namen; die Anleitung zur Beta auf dem Mac ist lokal |
| [Öffentlich nur Community](#öffentlich-nur-community-entschieden-7112026): `npm run release stable` erst 14 Tage nach der Beta; prüft den Stand (verbotene Dateien, Hinweis „nicht öffentlich“), legt den Schnappschuss in `websuite` an, das Release mit Paket, baut und prüft das Image aus genau diesem Stand und lädt es hoch | ✅ (7.11.2026, Probelauf; das erste echte Community-Release steht aus) |
| Business-Pakete und -Images nicht über die öffentliche Registry, sondern über den [Lizenzserver](editionen.md) | ✅ gebaut (7.11.2026): Registry im Lizenzserver, Images in der privaten Organisation; in Betrieb nehmen ○ |
| [Der Core allein](#öffentlich-nur-community-entschieden-7112026), in zwei Editionen: `npm run release -- business --push` legt den Core sofort im privaten Repository des Business-Core ab (muss privat sein; Organisation aus `MODULSTACK_BUSINESS_OWNER`), `community --push` 14 Tage später in `websuite-io/modulstack` (muss öffentlich sein) – `coreEntries`, ein Commit je Version, geprüft wie Community; `npm run release -- core --push` holt beides nach. Die Kopie besteht ihre eigenen Prüfungen – was WebSuite braucht, läuft dort nicht (`websuite` in Python und Vitest), die Doku baut aus `core/mkdocs.yml` (`npm run docs:build` nimmt die des Produkts, sonst die des Core) | ✅ gebaut (8.11.2026); das Repository auf öffentlich stellen und das erste Mal veröffentlichen ○ |
| Doku als Webseite (8.11.2026): `community --push` baut aus dem Tag das Image `websuite-io/docs` (docs.websuite.io und docs.modulstack.app, statisch, Caddy ohne Rechte, CSP nur eigene Quellen, keine Schriften von Google) – auf dem Server `docker compose pull && docker compose up -d` (`products/websuite/docs-site/`) | ✅ gebaut (8.11.2026); Server einrichten ○ |
| Server von Business-Kunden laden aus dem Entwicklungs-Repository bzw. vom Lizenzserver, Community-Server aus `websuite` | ✅ (7.11.2026): Business mit Schlüssel und Lizenzadresse über den Lizenzserver (Paket und Code als Bundle), sonst aus dem Repository |

## Auf dem Server

- **Installieren:** `install.sh --channel release|beta|alpha` (Vorgabe `release`). Der Kanal
  steht danach in `DATA_DIR/channel`.
- **Aktualisieren:** `update.sh` ohne Angabe holt die neueste Version des eigenen Kanals: Paket
  laden, Prüfsumme prüfen, **Sicherung**, Ordner tauschen, migrieren, Probestart, sonst zurück —
  wie heute, nur aus dem Paket statt mit `git pull` und Bau.
- **In der App:** Einstellungen → System → **Updates** zeigt Version und Kanal, ob es eine neuere
  gibt, und „Jetzt aktualisieren“. Die App darf selbst kein `sudo`: sie legt einen Auftrag ab,
  den der Dienst `modulstack-update` (systemd) abholt, und zeigt dessen Fortschritt.
- **Im Store:** jede Kachel zeigt die Stufe des Moduls (`stage` in `module.json`, heute schon
  „Beta“); eigene Kanäle je Modul kommen erst mit den [eigenen Repositories](repositories.md).

## Wechseln

| Richtung | Was passiert |
|---|---|
| nach oben (Release → Beta → Alpha) | sofort: die neueste Version des neuen Kanals wird installiert |
| nach unten (Alpha → Beta → Release) | **wartet**, bis der neue Kanal mindestens die laufende Version hat; bis dahin keine Updates. Die Datenbank kann nicht zurück — eine neuere Version hat sie schon umgebaut |
| sofort nach unten | nur mit der Sicherung, die vor dem Wechsel nach oben angelegt wurde: Daten von damals, alles danach ist weg; die App sagt das vorher deutlich |

## Was wegfällt

Läuft der eigene Server im Kanal Beta, fallen `prod.sh`, der worktree `websuite-produktiv/`
und der Zweig `beta` weg. Dazu: Beta auf dem Mac durch eine Seite über
die Kanäle ersetzen, die Regel „nur mit `./prod.sh update`“ streichen.

## Punkte

| Punkt | Status |
|---|---|
| Versionen mit Vorabstufe: `npm run release beta|stable` kennt `-beta.N` (`core/tools/release.mjs`); Alpha erst mit einer Action | ✅ Beta und Release |
| Forgejo-Action: Prüfungen, Tests, Paket bauen, an das Release hängen; `alpha` gleitend | entfällt vorerst — gebaut wird am Mac (entschieden 22.10.2026) |
| Alpha-Stände am Mac: `npm run release -- alpha --push` setzt `v<version>-alpha.N` (nur vor der ersten Beta der Version), Paket und Signatur, ohne Bundle und Image – rein intern | ✅ (7.11.2026, entschieden: Befehl am Mac statt Action) |
| [Vier Stränge](#vier-stränge-entschieden-7112026): Kanäle `alpha`, `beta`, `business`, `community` in `channels.py`/`channels.rs`, `update.sh`, `install.sh`, App; `npm run release -- business` (letzte Beta wird `vX.Y.Z`, Bundle `snapshot/business`, Image `latest`) und `-- community` (14 Tage nach Business); Beta mit Bundle `snapshot/beta` und Image `beta` | ✅ (7.11.2026) |
| `install.sh --channel`, `update.sh` aus dem Paket statt aus Git, Sicherung vor jedem Update | ✅ |
| Dienst `modulstack-update` und Einstellungen → Über → Updates (Kanal wählen, aktualisieren, Fortschritt) | ✅ |
| Wechseln nach unten: warten oder Sicherung zurückspielen | 🚧 warten ✅; sofort zurück mit der Sicherung offen |
| Erste Beta auf dem eigenen Server; danach `prod.sh` und `websuite-produktiv/` entfernen | ○ braucht der Betreiber: Token, `npm run release -- beta --push`, Update per `get.sh` |

**Fertig, wenn** ein Befehl am Mac einen Stand zur Beta macht und der eigene Server ihn ohne
Zutun installiert, und ein Wechsel nach Release dort wartet, bis Release gleichzieht.

Erledigt (22.10.2026): Kanal-Regel (`channels.py`), `npm run release`, `modulstack-update --channel`
mit Paket, Prüfsumme, Sicherung und Rückweg, Units für App und Nacht, Einstellungen → Über →
Updates. Geprüft auf einem frischen Debian 13 mit eigenem Test-Repository: Installation im Kanal
Beta, Update beta.1 → beta.2 in 3 s, kaputte beta.3 zurück samt Daten (dabei ein Fehler gefunden:
`pg_restore` konnte die root-eigene Sicherung nicht lesen, nachdem die Datenbank schon gelöscht
war), Wechsel zu Release wartet, nachts keine Wiederholung der gescheiterten Version, beta.4
nachts, beta.5 → beta.6 per Knopf in der App. Offen: die erste echte Beta auf dem eigenen Server
und das Abschalten von `prod.sh`.

## Entschieden (22.10.2026)

- **Gebaut wird am Mac**, nicht in einer Forgejo-Action: `npm run release beta|stable` prüft,
  baut Oberfläche und Doku, setzt den Tag, pusht und hängt das Paket über die Forgejo-API an das
  Release (Token in `FORGEJO_TOKEN`). Ein Runner ist nicht nötig. **Alpha** (ein Paket je Push)
  kommt erst mit einer Action; bis dahin gibt es die Kanäle Beta und Release.
- **Automatisch aktualisieren: ein Schalter je Server** in Einstellungen → Updates. Vorgabe: an
  im Kanal Beta, aus im Kanal Release. Ist er an, holt der Server nachts die neueste Version
  seines Kanals.
- **Aus Beta wird ein Release** von Hand mit `npm run release stable`, sobald eine Beta eine
  Woche ohne Fehler lief.

## Aufbau

- **Welche Version ist die neueste eines Kanals:** `core/backend/platform/channels.py`, nur
  Standardbibliothek. Die App nutzt es, und `modulstack-update` (root) nutzt eine root-eigene
  Kopie unter `/usr/local/lib/modulstack/` — wie `node.sh`, aus demselben Grund.
- **Was die App will**, steht in `DATA_DIR/update.json` (Kanal, automatisch) und als Auftrag
  `DATA_DIR/update-request`. Die App schreibt nur dorthin; sie darf kein `sudo`. Die Units
  `modulstack-update.path` (Auftrag) und `modulstack-update.timer` (nachts) starten
  `modulstack-update` als root. Der Stand des Updates steht in `/var/lib/modulstack-update/`
  (root-eigen, für die App nur lesbar).
- **Ein Update:** neueste Version des Kanals bestimmen; ist sie nicht neuer als die laufende,
  nichts tun (so wartet ein Wechsel nach unten von selbst). Sonst lädt der Dienst-Benutzer das
  Paket und prüft die Prüfsumme; root sichert die Datenbank (`pg_dump`, die letzten fünf) und
  tauscht, migriert und startet neu. Antwortet der Server danach nicht, kommen der alte Code,
  die alte Oberfläche und die Datenbank aus der Sicherung zurück.
