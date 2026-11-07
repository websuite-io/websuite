# Testversion 0.1 — Empfang und Demo je Interessent

**Status:** ○ geplant (19.10.2026). Braucht
[Core 1.3, Testversion](../../../../roadmap/v1-3/testversion.md) und die Demo-Daten aus
CRM 0.4.1, Skript 0.11.1, Ticket 0.2.1 und Kunden-Portal 0.2.1.

| Punkt | Status |
|---|---|
| [Image und Demo-Container](#image-und-demo-container) | ○ |
| [Modul und Empfang](#modul-und-empfang) | ○ |
| [Lead ins CRM](#lead-ins-crm) | ○ |
| [Aufräumen und Übersicht](#aufräumen-und-übersicht) | ○ |
| [Betrieb](#betrieb) | ○ |

## Image und Demo-Container

- Ein mehrstufiges `Dockerfile`: Python mit gunicorn, Node mit `node_modules`, vorgebautes
  Frontend, Caddy im Container (statische Dateien, `/api` → gunicorn, wie `Caddyfile.beta`).
- `entrypoint.sh` migriert und startet Caddy und gunicorn.
- Ein Demo-Container wird so gestartet:

  ```
  docker run -d --name demo-<id> --network demos --memory 1200m --cpus 1 \
    -e MODULSTACK_PRODUCT=websuite_demo -e MODULSTACK_DEMO_EXPIRES=<Zeitpunkt> \
    -e MODULSTACK_ALLOW_PACKAGE_UPLOAD=0 -e MODULSTACK_BLOCK_PRIVATE_NETWORKS=1 \
    -e MODULSTACK_STORE_CATALOG=<Katalog> …
  ```

## Modul und Empfang

`modules/testversion/` (Label `testversion`, Berechtigungen `public`, `network`). Es ist nur im
Produkt `products/demo_empfang/product.json` enthalten, das dasselbe Image nutzt.

- **Modell `Demo`:**
  - Kennung (4–6 Zeichen), Vorname, Nachname, E-Mail, Firma, Telefon, `utm`, IP-Hash
  - Start und Ablauf, Status (startet/läuft/gelöscht/fehler), Stand des Leads
- **Öffentliche Seite `/testversion`:** Formular → Warteansicht (Abfrage alle 2 s) →
  Zugangsdaten.
- **Öffentlicher Router `/api/testversion`:**
  - `POST /start` prüft Grenzen und Honeypot, startet die Demo im Hintergrund und wartet auf
    `/api/health`. Danach `docker exec … manage.py demo_setup`.
  - `GET /status/<id>` gibt die Zugangsdaten einmal an die startende Sitzung heraus.
  - `GET /tls-ask` für Caddy.
- Docker-Aufrufe stehen hinter einer kleinen Schnittstelle (`docker.py`), damit die Tests ohne
  Docker laufen.

## Lead ins CRM

- Nach dem Start mit `httpx` an `CRM_URL`, mit `CRM_API_KEY` über `/api/db`: Organisation,
  Kontakt, Lead mit Quelle „Testversion“, UTM in den Notizen.
- Fehler werden vermerkt und beim Aufräumen erneut versucht.

## Aufräumen und Übersicht

- `manage.py testversion_cleanup` läuft alle 10 Minuten:
  - löscht abgelaufene Demos (`docker rm -f`), Status „gelöscht“,
  - überträgt offene Leads erneut.
- Für den Betreiber eine Seite mit allen Demos (läuft/gelöscht, Restzeit, Lead übertragen) und
  „jetzt löschen“.

## Betrieb

- `deploy/demo/`: `compose.yaml` (Caddy, Empfang; Netz `demos` mit `enable_icc=false`),
  `Caddyfile` (`demo.<domain>` → Empfang, `*.demo.<domain>` → `demo-<id>:8000` mit TLS „on
  demand“), `.env.example`.
- Betriebsanleitung `docs/backend/testversion.md`: DNS, `.env`, API-Schlüssel im CRM,
  `docker compose up -d`.

**Fertig, wenn** ein Interessent über einen Link mit Parametern eine eigene Demo startet, sich
anmeldet, Demo-Daten sieht, ein Modul aus dem Store installiert, als Lead im CRM erscheint, und
die Demo nach Ablauf verschwindet.
