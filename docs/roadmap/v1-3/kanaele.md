# Update-Kanäle: Alpha, Business, Community

**Stand:** Plan vom 20. Oktober 2026. Gehört zu [Core 1.3](index.md). Braucht die
öffentlichen Repositories ([Veröffentlichen](repositories.md#veröffentlichen)) und den
Actions-Runner.

> **Umbenannt am 6.11.2026:** Aus **Beta** wird **Business**, aus **Release** wird **Community**; die
> Kanäle sind jetzt zugleich die Ausgaben (Business-Edition, Community-Edition), siehe
> [Business und Community](#business-und-community-entschieden-6112026). Wo unten noch „Beta“ und
> „Release“ steht, ist der Stand vom 20./22.10.2026 gemeint; der Aufbau gilt unverändert.

**Gewünscht:** Statt der Beta auf dem Mac (`modulstack-productive/`, `prod.sh`) läuft die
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
| `websuite-io/websuite-dev` | privat | Entwicklung: `main`, alle Tags (Alpha, Business, Community), Releases mit Paketen; Schutz von `main` mit der Prüfung „sicherheit“ |
| `websuite-io/websuite` | **öffentlich** | nur Community: **ein Commit je Release** („WebSuite vX.Y.Z“, der Stand des Tags auf dem vorigen), der Tag, das Release mit Paket und das Image `websuite:<version>`/`latest`. Den Verlauf der Entwicklung sieht man dort nicht. Leer bis zum ersten Community-Release nach dem 7.11.2026 |
| `websuite-io/websuite-archiv` | privat, archiviert | der Verlauf vor der Bereinigung vom 7.11.2026 mit den alten Releases – nie veröffentlichen |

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
| Kanalnamen `alpha`, `business`, `community` in `channels.py` (und `channels.rs`, Programm des Update-Dienstes), `install.sh`, `update.sh`, `release.mjs` (`business`, `stable`), Aliase für `beta` und `release` | ○ |
| Migration der Einstellung `DATA_DIR/channel` und des Tags (`-beta.N` bleibt lesbar) | ○ |
| Kopfzeile: Abzeichen je Kanal (Business ohne „Beta“), Texte in den Einstellungen → Updates | ○ |
| Lizenzschlüssel für Business, Prüfung beim Laden der Pakete, Rückfall auf Community | ○ |
| Doku: Beta auf dem Mac und `docs/websuite/` auf die neuen Namen | ○ |
| [Öffentlich nur Community](#öffentlich-nur-community-entschieden-7112026): `npm run release stable` erst 14 Tage nach der Beta; prüft den Stand (verbotene Dateien, Hinweis „nicht öffentlich“), legt den Schnappschuss in `websuite` an, das Release mit Paket, baut und prüft das Image aus genau diesem Stand und lädt es hoch | ✅ (7.11.2026, Probelauf; das erste echte Community-Release steht aus) |
| Business-Pakete und -Images nicht über die öffentliche Registry, sondern über den [Lizenzserver](editionen.md) | ○ |
| Server von Business-Kunden laden aus `websuite-dev` bzw. vom Lizenzserver, Community-Server aus `websuite` | ○ |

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

Läuft der eigene Server im Kanal Beta, fallen `prod.sh`, der worktree `modulstack-productive/`
und der Zweig `beta` weg. Dazu: Beta auf dem Mac durch eine Seite über
die Kanäle ersetzen, die Regel „nur mit `./prod.sh update`“ streichen.

## Punkte

| Punkt | Status |
|---|---|
| Versionen mit Vorabstufe: `npm run release beta|stable` kennt `-beta.N` (`core/tools/release.mjs`); Alpha erst mit einer Action | ✅ Beta und Release |
| Forgejo-Action: Prüfungen, Tests, Paket bauen, an das Release hängen; `alpha` gleitend | entfällt vorerst — gebaut wird am Mac (entschieden 22.10.2026) |
| `install.sh --channel`, `update.sh` aus dem Paket statt aus Git, Sicherung vor jedem Update | ✅ |
| Dienst `modulstack-update` und Einstellungen → Über → Updates (Kanal wählen, aktualisieren, Fortschritt) | ✅ |
| Wechseln nach unten: warten oder Sicherung zurückspielen | 🚧 warten ✅; sofort zurück mit der Sicherung offen |
| Erste Beta auf dem eigenen Server; danach `prod.sh` und `modulstack-productive/` entfernen | ○ braucht Dustin: Token, `npm run release -- beta --push`, Update per `get.sh` |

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
