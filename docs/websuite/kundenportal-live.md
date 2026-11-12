# Kunden-Portal live schalten

Der Weg von der Entwicklung zu einem Portal, das Kunden über das Internet erreichen — mit
Nextcloud Deck für die Anliegen und dem Kundenordner in Nextcloud für Anhänge. Stand 26.10.2026.

## Vorher

| Was | Wofür | Wer |
|---|---|---|
| **Nextcloud-Dienstbenutzer** mit App-Passwort (Nextcloud → Einstellungen → Sicherheit), Mitglied im Deck-Board der Tickets, Schreibrecht auf `/Kunden` | Karten, Kommentare, Anhänge, Inbox | Betreiber |
| **Server** mit Docker (oder Libre Workspace „Eigene App“) und eine **Domain** wie `portal.example.com` mit DNS-Eintrag auf den Server | das Portal im Internet, HTTPS | Betreiber |
| **Mail (SMTP)**: Server, Port, Benutzer, Passwort, Absender | Einladungen, Anmeldelinks, Antworten | Betreiber |
| **Forgejo-Token** (`MODULSTACK_FORGEJO_TOKEN`) und OK zum Push | Release und Image veröffentlichen | Betreiber |

## 1 · Nextcloud prüfen

In der Entwicklung unter Einstellungen → Verbindungen eine Verbindung der Art **Nextcloud** anlegen
(Adresse, Dienstbenutzer, App-Passwort), dann:

```bash
.venv/bin/python core/backend/manage.py nextcloud_probe --connection "<Name>" --board "<Board>" --ordner "/Kunden/Test GmbH"
```

Das Programm legt eine Testkarte an, schreibt einen Kommentar, legt eine Datei in die Inbox und an
die Karte, liest den Kalender und räumt danach auf. Am Ende steht „bereit für den Echtbetrieb: ja/nein“
und was im Code anzupassen ist.

## 2 · Release und Image

```bash
npm run release -- beta --push                 # Tag, Paket, Katalog im privaten Entwicklungs-Repository (braucht den Forgejo-Token)
```

**Images in `forgejo.bit-tag.com/websuite-io/…` sind öffentlich** – Pakete sind bei Forgejo so sichtbar wie
ihre Organisation, nicht wie ihr Repository. Dorthin kommen nur Community-Versionen, mit dem Release
für Community (`npm run security:image` vorher):

```bash
docker build -f products/websuite/docker/Containerfile -t forgejo.bit-tag.com/websuite-io/websuite:<version> .
docker push forgejo.bit-tag.com/websuite-io/websuite:<version>
```

## 3 · Auf dem Server

**Schon mit dem Installer eingerichtet** (`core/deploy/linux/install.sh`, etwa neben Libre Workspace):
kein Docker nötig — die neue Beta holen, fertig:

```bash
sudo modulstack-update --channel     # neueste Version des Kanals: Sicherung, Code, Migrationen, Neustart
```

Antwortet der Server danach nicht, rollt das Skript Code, Oberfläche und Datenbank selbst zurück. Das
Portal steht dann unter `https://<adresse-der-websuite>/kundenportal`. Eine eigene Adresse für das
Portal (`portal.example.org`) braucht zusätzlich einen Caddy-Block und `MODULSTACK_ALLOWED_HOSTS` in
`/etc/modulstack/modulstack.env` — siehe „Zweites Unternehmen mit eigener Adresse“ unten.

**Neu mit Docker:**

```bash
mkdir websuite && cd websuite
# compose.yaml, .env.example aus products/websuite/docker/ hierher kopieren
cp .env.example .env    # WEBSUITE_DOMAIN, WEBSUITE_DB_PASSWORD, SMTP …
COMPOSE_PROFILES=proxy docker compose up -d    # ohne eigenen Proxy davor; sonst ohne Profil
docker compose exec websuite /app/products/websuite/docker/entrypoint.sh manage createsuperuser
```

Steht schon ein Proxy davor (Libre Workspace, Traefik), das Profil weglassen und den Proxy auf
`127.0.0.1:${WEBSUITE_PORT}` zeigen lassen. Einzelheiten: `products/websuite/docker/README.md`.

## 4 · Daten

In dieser Reihenfolge, jeweils zuerst mit `--probe` ansehen:

```bash
M="docker compose exec websuite /app/products/websuite/docker/entrypoint.sh manage"
$M crm_nocodb_import --user <admin>
$M crm_nummern_umstellen --probe
$M crm_nummern_umstellen
$M leistungen_nocodb_import --nur produkte
$M projekte_nocodb_import
$M leistungen_nocodb_import
$M tickets_nocodb_import
$M projekte_nummern_umstellen --probe
$M projekte_nummern_umstellen
```

Übernommene Leistungen sind im Portal zuerst verborgen — je Leistung „Im Portal zeigen“ setzen.

## 5 · Einrichten in der WebSuite

1. Einstellungen → Verbindungen: Nextcloud (wie in Schritt 1), Mail prüfen.
2. Tickets → Einstellungen → Deck: Board, Spalten für die Status, Unterordner „Inbox“.
3. CRM → Einstellungen → Nextcloud: Wurzelordner `/Kunden`.
4. Je Kunde im CRM: Nextcloud-Ordner setzen (oder „Anlegen“), Status „Kunde“.
5. CRM → Einstellungen → Kunden-Portal: Erweiterungen (Leistungen, Projekte, Rechnungen).
6. Mehrere Unternehmen mit eigenem Portal: [unten](#zweites-unternehmen-mit-eigener-adresse).

## Zweites Unternehmen mit eigener Adresse

Ein Portal je Unternehmen ([Core 1.3.5, Stufe 4](../roadmap/v1-3-5/index.md#stufe-4-kunden-portal-je-unternehmen)),
etwa `portal.example.org` neben der WebSuite:

1. **DNS:** die Adresse zeigt auf denselben Server wie die WebSuite.
2. **Proxy:** Caddy liefert die Adresse an dieselbe WebSuite aus (ein zweiter Name im selben Block,
   z. B. `websuite.example.org, portal.example.org { … }`) — Caddy holt das Zertifikat selbst.
3. **Freigeben:** die Adresse in `WEBSUITE_ALLOWED_HOSTS` (Docker, `.env`) bzw.
   `MODULSTACK_ALLOWED_HOSTS` eintragen, mehrere mit Komma, und neu starten. Ohne das antwortet der
   Server dort mit 400.
4. **Einstellen:** Einstellungen → Organisation → Unternehmen → das Unternehmen: Adresse des
   Kunden-Portals (`portal.example.org`), Logo, Farbe, Absender der Mails. Der grüne Punkt neben der
   Adresse sagt, dass der Server sie annimmt.
5. **Mails:** der Absender muss über den SMTP-Server verschicken dürfen (SPF/DKIM der Domain).
6. **Ansprechpartner und KI:** CRM → Einstellungen → Kunden-Portal mit dem Unternehmen oben im
   Umschalter (unter „Alle“ steht eine Auswahl).
7. **Zugänge:** an der Organisation im CRM im gewählten Unternehmen anlegen oder einladen — Links in
   den Mails führen dann auf die neue Adresse. Ein Kunde beider Unternehmen hat zwei Zugänge.

Prüfen: die Adresse im privaten Fenster öffnen (Logo und Farbe auf der Anmeldeseite), mit einem
Zugang des anderen Unternehmens anmelden (muss scheitern), mit einem eigenen anmelden.

## 6 · Erster Kunde (Probe von Ende zu Ende)

1. An einer Test-Organisation „Einladungslink erstellen“ → Link an eine eigene Adresse.
2. Registrieren, im Portal ein Anliegen mit Bild anlegen.
3. Prüfen: Karte in Deck mit Bild, Datei in `/Kunden/<Kunde>/Inbox`, Ticket in der WebSuite mit Nummer
   `O…PR…T1`.
4. In Deck antworten (Kommentar) → erscheint im Portal, Mail kommt an.
5. Im CRM die Kundenansicht öffnen (Auge) und prüfen, was der Kunde sieht.

Erst danach echte Kunden einladen.
