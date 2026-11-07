# Testversion (Demo-Modus)

**Status:** ○ geplant (19.10.2026). Für das Modul [Testversion](../../module/testversion/index.md).

Interessenten sollen WebSuite ausprobieren, ohne dass jemand ein Konto anlegt: Link öffnen,
Formular mit den eigenen Daten ausfüllen, zufällige Zugangsdaten bekommen und eine **eigene,
frische WebSuite mit Demo-Daten** nutzen. Nach **24 Stunden** wird sie gelöscht. Jeder Start
landet als Lead im echten CRM.

## Entschieden

- **Eine Instanz je Interessent**, als eigener Docker-Container. Eine gemeinsame Installation
  geht nicht: CRM, Tickets, `team_members`, Verbindungen, Marke und Fusszeile gelten für die
  ganze Installation, Besucher sähen sich gegenseitig.
- **Adresse je Demo:** `<id>.demo.<domain>` über Wildcard-DNS. Jede Demo hat damit ihre eigene
  Herkunft und eigene Cookies.
- **Rechte:** Der Interessent ist Admin seiner Demo.
  - Module darf er **nur aus dem Store** installieren; eigene Pakete hochladen ist aus.
  - Libre Workspace ist nicht dabei.
- **Laufzeit:** 24 Stunden, danach wird der Container samt Daten gelöscht.

## Aufbau

```
Interessent ─► demo.<domain>            Empfang (Formular, startet Demos, Lead ins CRM)
            └► <id>.demo.<domain>       eigener Container „demo-<id>“ (WebSuite, 24 h)
Caddy (zentral): demo.<domain>   → empfang:8000
                 *.demo.<domain> → demo-<id>:8000, TLS „on demand“ (Empfang sagt, welche gelten)
```

- **Ein Image für alles:** Python mit gunicorn, Node mit `node_modules` (für den Neubau nach
  einer Modulinstallation), vorgebautes Frontend, Caddy im Container.
- **Daten liegen im Container** (`MODULSTACK_DATA_DIR`, kein Volume). Der Installer schreibt
  in `modules/` und `build/` des Containers, eine Installation bleibt also in ihrer Demo.
  `docker rm -f` löscht alles.
- **Leistung:**
  - Eine ruhende Demo braucht etwa 100–150 MB RAM und kaum CPU.
  - Eine Modulinstallation baut das Frontend neu: 1–2 Minuten, bis etwa 1 GB RAM.
  - Je Container gilt `--memory 1200m --cpus 1`, gleichzeitig laufen höchstens `DEMO_MAX`
    (Vorgabe 15) Demos.
- **Der Empfang steuert Docker** über den Docker-Socket. Das ist root-gleich auf dem Host — eine
  bewusste Entscheidung für einen eigenen Demo-Server, auf dem sonst nichts läuft.

## Was der Core dafür braucht

| Punkt | Status |
|---|---|
| [Demo-Daten anmelden, `demo_setup`](#demo-daten-anmelden-demo_setup) | ○ |
| [Hinweis „Testversion“](#hinweis-testversion) | ○ |
| [Kein Weg ins interne Netz](#kein-weg-ins-interne-netz) | ○ |
| [Nur Module aus dem Store](#nur-module-aus-dem-store) | ○ |
| [Kleinigkeiten](#kleinigkeiten) | ○ |

### Demo-Daten anmelden, `demo_setup`

- `register_demo_data(fn, module=…)` in `core/backend/registry/`. Module melden in `ready()` an;
  `fn(user)` legt idempotent Beispieldaten an.
- `manage.py demo_setup --username --password --first-name --last-name --email --company`:
  - legt ein Konto mit `is_staff` an,
  - bestätigt die Lizenz (`write_license`, „Testversion“), damit niemand in der Einrichtung landet,
  - ruft die Demo-Daten aller Module in Modulreihenfolge auf,
  - gibt das Ergebnis als JSON aus.
- Die Daten selbst bringen die Module mit: [CRM 0.4.1](../../module/crm/roadmap/index.md),
  [Skript 0.11.1](../../module/skript/roadmap/index.md),
  [Ticket 0.2.1](../../module/tickets/roadmap/index.md),
  [Kunden-Portal 0.2.1](../../module/kunden-portal/roadmap/index.md).

### Hinweis „Testversion“

`MODULSTACK_DEMO_EXPIRES=<Zeitpunkt>`:

- `/api/info` nennt `demo: {expires}`.
- Die Kopfzeile zeigt neben dem Logo ein Abzeichen „Testversion · noch 23 h“, wie heute
  „Beta“; der Tooltip nennt den Löschzeitpunkt.

### Kein Weg ins interne Netz

Ein Demo-Admin kann Verbindungen anlegen (NocoDB). Ohne Schutz könnte er damit andere Demos oder
den Empfang ansprechen.

- Mit `MODULSTACK_BLOCK_PRIVATE_NETWORKS=1` lehnt `core/backend/outbound/client.py` Ziele in
  privaten, Loopback- und Link-Local-Netzen ab, auch nach Auflösung des Namens.
- Dazu schaltet das Docker-Netz `demos` die Verbindung zwischen Containern ab (`enable_icc=false`).

### Nur Module aus dem Store

- Mit `MODULSTACK_ALLOW_PACKAGE_UPLOAD=0` lehnen `POST /api/modules/install` und `/update`
  (ZIP hochladen) mit 403 ab.
- `/api/modules` meldet `upload_allowed: false`; Einstellungen → Module blenden „Paket
  hochladen“ aus.
- Der Store installiert weiter: Adresse und Prüfsumme kommen aus dem Katalog
  (`MODULSTACK_STORE_CATALOG`, vom Betreiber gesetzt), nie aus der Anfrage.

### Kleinigkeiten

- Die Anmeldeseite füllt den Benutzernamen aus `?username=` vor.
- gunicorn in `core/backend/requirements.txt`; der Installer startet über
  `MODULSTACK_RESTART_CMD` mit einem HUP an gunicorn neu.
- Produkt `products/websuite_demo/product.json`: wie `websuite`, ohne Libre Workspace.

**Fertig, wenn** `demo_setup` in einem leeren Datenordner eine benutzbare WebSuite mit
Demo-Daten anlegt, das Abzeichen erscheint und Tests zeigen: kein Upload, kein Ziel im internen
Netz.
