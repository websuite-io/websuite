# Version 1.1 — der Server

**Status:** ○ geplant.

Ein eigener Server mit Domain, HTTPS und PostgreSQL. Er stand zuerst in
[0.7](../v0-7/index.md) und ist bewusst nach hinten gerückt: bis dahin läuft modulstack.app lokal,
und über `localhost` gibt der Browser Kamera und Mikrofon frei. Gebaut und geprüft wird am Mac.

Der Server bleibt trotzdem der Riegel vor allem, was **am echten Handy** geprüft werden muss —
ohne HTTPS gibt dort kein Browser Kamera oder Mikrofon frei. Daran hängen der
[Handy-Rahmen aus 0.8](../v0-8/index.md#der-rahmen-fürs-handy),
[Video und Teleprompter (Skript 0.9)](../../module/skript/roadmap/v0-9/index.md) und die
mobile Lead-Liste mit Anruf-Knopf ([CRM 0.1](../../module/crm/roadmap/v0-1/index.md)).

| Punkt | Aufwand | Status |
|---|---|---|
| [Betrieb: Server, Caddy, PostgreSQL](#betrieb-server-caddy-postgresql) | 2–3,5 Tage | ○ |
| [Sicherheit, der Rest aus 0.7](#sicherheit-der-rest-aus-07) | Stunden, je Posten | ○ |
| [Offener Quellcode, sicher betrieben](#offener-quellcode-sicher-betrieben) | ein bis zwei Tage | ○ |
| [Fehler melden](#fehler-melden) | ein Tag | 🚧 Dialog, Ablage, E-Mail ✅ |

## Betrieb: Server, Caddy, PostgreSQL

Eigene Seite: [Inbetriebnahme](betrieb.md).

Entschieden: eigener Server mit Domain, Docker Compose, PostgreSQL, Caddy. Der Plan enthält
die Dateien vollständig, die Schrittliste, den Datenumzug und eine Tabelle dessen, was in
welcher Reihenfolge schiefgeht. Offen sind drei Prüfungen vor dem ersten Bauen — siehe
[Entscheidungen](../index.md#entscheidungen-die-noch-fallen-müssen).

Der Plan entstand vor dem Umzug der Ordner; welche alten Pfade heute wo liegen, steht oben
auf der Seite.

**Fertig, wenn** am Handy unter der eigenen Domain ein Video aufgenommen, gespeichert,
abgespielt und vorgespult werden kann (Probe 6 der Schrittliste).

## Sicherheit, der Rest aus 0.7

Sieben von neun Posten sind mit [0.7](../v0-7/index.md#sicherheit-vor-dem-tag-x) erledigt.
Hier bleibt, was erst mit dem Server zählt oder eine Entscheidung ist:

- [Posten 4 — Es gibt keinen Betriebsstand](../v0-7/sicherheit.md#4--es-gibt-keinen-betriebsstand).
  Wird mit dem Betrieb oben erledigt.
- [Posten 9 — Freies Gestaltungs-CSS](../v0-7/sicherheit.md#9--freies-gestaltungs-css-eine-entscheidung-nicht-heute).
  Eine Entscheidung, keine Korrektur.
- Die Netzstimme aus [Posten 1](../v0-7/sicherheit.md#1--die-spracherkennung-sagt-nicht-wohin-sie-spricht):
  das Vorlesen eines Einwands nimmt eine Netzstimme, wo keine lokale deutsche da ist. Sie
  abzuschalten ist ebenfalls eine Entscheidung.

## Offener Quellcode, sicher betrieben

Gewünscht am 18. Oktober 2026. Der Quellcode ist öffentlich (AGPL); wer ein öffentliches Portal
betreibt — etwa ein Rechenzentrum —, muss seine Fassung jedem Nutzer anbieten (§ 13). Das ist
gewollt: jeder kann nachsehen, wie Rechte geprüft werden. Die Sicherheit hängt deshalb **nie**
daran, dass Code geheim ist, sondern an Geheimnissen, die nie im Code stehen (Tokens,
Schlüssel, Daten, interne Adressen) — und daran, wie schnell Lücken geschlossen werden.

- **Link „Quellcode“ in der App** (Einstellungen → Info und Fuss der Anmeldeseite): führt auf
  die Fassung, die gerade läuft — Core und installierte Module mit Version bzw. Commit. Wer
  Änderungen betreibt, trägt seine eigene Adresse ein. Damit ist § 13 im Normalfall von Haus aus
  erfüllt. Ein erster Schritt steht (19.10.2026): „Quellcode auf GitHub“ im Fuss jeder Seite und
  unter Einstellungen → Lizenzen, auf `github.com/websuite-io` (`license/source.ts`) — noch nicht
  auf die laufende Fassung und noch nicht vom Betreiber änderbar. Frage dazu an den Anwalt: Aufgaben, Abschnitt 4.
- **Meldeweg für Sicherheitslücken:** `SECURITY.md` in jedem Repository, Kontaktadresse, ein
  nicht öffentlicher Weg (keine öffentlichen Issues für Lücken), zugesagte Reaktionszeit.
  Erledigt: [`SECURITY.md`](../../../SECURITY.md) am 21.10.2026 — Mail an `security@bit-tag.com`,
  Eingang in 3 und Einschätzung in 10 Werktagen, abgestimmte Veröffentlichung nach höchstens 90 Tagen.
- **Abhängigkeiten prüfen:** `npm audit` und `pip-audit` bei jedem Push und regelmässig;
  bekannte Lücken in Bibliotheken melden sich, statt zu warten.
- **Geheimnisse suchen:** bei jedem Push nach versehentlich eingecheckten Tokens und Schlüsseln
  suchen (z. B. gitleaks); ein Fund hält den Push auf.
- **Sicherheits-Updates** kommen über denselben Weg wie die übrigen Updates und werden im
  Fenster [„Was ist neu“](../v1-3/index.md#was-ist-neu) als solche markiert.

## Fehler melden

Gewünscht am 18. Oktober 2026: ein Knopf **„Fehler melden“** neben „Support“, damit Nutzer
einen Fehler melden können, ohne zu wissen, wohin.

- **Wo:** im Kontomenü und im Menü „Support“ (Desktop), auf jeder Seite erreichbar — ohne
  Desktop im Kontomenü des Core.
- **Dialog:** Was ist passiert? Was hast du erwartet? Optional ein Bildschirmfoto. Automatisch
  dabei — sichtbar, bevor man absendet: Adresse der Seite, Version von Core und Modulen,
  Browser, Sprache, letzte Fehlermeldungen der Seite. Keine Daten aus Tabellen, keine Tokens.
- **Wohin** (Einstellungen, nur Admins): an eine E-Mail-Adresse, als Issue in Forgejo/GitHub
  (über eine [Verbindung](../../backend/verbindungen.md) des Core) oder — sobald es das
  [Ticket-Modul](../../module/tickets/index.md) gibt — als Ticket. Ohne Ziel ist der Knopf aus.
- **Sicherheitslücken** gehören nicht dorthin: der Dialog verweist für sie auf den
  nicht öffentlichen Meldeweg (oben).
- Bestätigung als Toast; wer gemeldet hat, sieht seine Meldungen später unter Einstellungen →
  Info.

🚧 **Teilweise erledigt** (19.10.2026), vorgezogen: [Fehler melden](../../backend/fehler-melden.md) —
Dialog mit sichtbaren Angaben, Ablage in der Datenbank, Einstellungen → Fehlermeldungen (Admins),
E-Mail über `MODULSTACK_SMTP_*`; im Kontomenü und im Support-Menü des Desktops. Offen: Issue in
Forgejo/GitHub, Ticket, „Meine Meldungen“ für jedes Konto.

