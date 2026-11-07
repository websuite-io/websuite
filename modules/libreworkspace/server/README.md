# Erweiterung für Libre Workspace

Der Server-Teil des Moduls `libreworkspace`. Er läuft **nicht** in modulstack.app, sondern als
eigener Dienst auf dem Server von Libre Workspace und nutzt dessen Bibliotheken, Datenbank
und Warteschlange. An Libre Workspace selbst ändert sich nichts.

Herkunft: `portal/websuite/` aus dem eingefrorenen Fork `websuite-io/WebSuite`
(Tag `websuite-v0.7.0-beta`, Commit `0603e01`). Der Paketname `websuite` ist geblieben,
damit Code und Tests unverändert laufen.

| Datei | Wozu |
|---|---|
| `websuite/settings_service.py` | Einstellungen des Dienstes: nur `/api/v2/`, nur mit Schlüssel |
| `websuite/urls_service.py` | ohne Anmeldung, Einrichtungs-Assistent und Marke |
| `websuite/api/modulstack_key.py` | der Schlüssel für modulstack.app (`Authorization: Bearer`) |
| `websuite/api/views_health.py` | Gesundheit (Server 0.1.3): `GET /api/v2/health/overview/` (Apps mit Teilen, Dienste ohne App, RAM, Platten, Last) und `GET /api/v2/health/apps/<id>/check/?lines=20` (Prüfungen, Logs, geschwärzt mit `redact.py`), nur Administratoren |
| `websuite/api/system_health.py`, `pcp_history.py` | Server 0.1.5: `GET /api/v2/health/system/` (SMART, RAID, LVM, Updates, fehlgeschlagene Units, Timer, Cockpit/PCP), `GET /api/v2/health/history/?range=1h|24h|7d` (PCP: pmproxy, sonst `pmrep`), `GET /api/v2/health/cockpit/` - nur lesend |
| `websuite/api/protocol.py`, `views_protocol.py` | Server 0.1.5: `GET /api/v2/protocol/status/`, `logins/`, `commands/`, `sessions/`, `sessions/<id>/` - Journal, auditd, sudo-I/O, nur lesend, geschwärzt |
| `websuite/api/forwarding.py` | Server 0.1.5, Stufe 4: `GET /api/v2/protocol/forwarding/` - Zustand der Weitergabe an einen anderen Server (Einstellung von `websuite-host`, Zähler von rsyslog/impstats, Dateien der Warteschlange), nur lesend |
| `websuite/api/views_ai.py` | `GET /api/v2/ai/credentials/?sub=…`: Zugang eines Kontos zum KI-Gateway (`ai_service.get_user_ai_credentials`), nur mit diesem Schlüssel |
| `bin/libreworkspace-modulstack-ext` | Start mit gunicorn auf `127.0.0.1:11124` |
| `bin/libreworkspace-modulstack-key` | erzeugt den Schlüssel, speichert nur den Hash |
| `systemd/libreworkspace-modulstack-ext.service` | die Unit |

## Von Hand einrichten (bis es das Paket gibt, libreworkspace 0.3)

```bash
# als root auf dem Server von Libre Workspace
cp -r server /usr/lib/libre-workspace-modulstack
cp server/systemd/libreworkspace-modulstack-ext.service /etc/systemd/system/
/usr/lib/libre-workspace-modulstack/bin/libreworkspace-modulstack-key   # Schlüssel notieren
systemctl daemon-reload && systemctl enable --now libreworkspace-modulstack-ext
curl -s -H "Authorization: Bearer <schlüssel>" http://127.0.0.1:11124/api/v2/status/
```

In modulstack.app dann `MODULSTACK_LW_EXT_URL=http://127.0.0.1:11124` und
`MODULSTACK_LW_EXT_KEY=<schlüssel>`.

## Aktualisieren für Server 0.1.3 (Gesundheit)

Das Modul fragt ab 0.1.3 die neuen Endpunkte `/api/v2/health/…`. Ohne Update läuft es weiter wie
bisher (Zustand je App über `/api/v2/apps/health/`), nur ohne Teile, Server-Werte, Prüfung und
Ausfälle der Teile — die Seite „Gesundheit“ sagt dann, dass die Erweiterung zu alt ist.

```bash
# als root auf dem Server von Libre Workspace, im ausgecheckten Repository
cp -r modules/libreworkspace/server/websuite /usr/lib/libre-workspace-modulstack/
systemctl restart libreworkspace-modulstack-ext
curl -s -H "Authorization: Bearer <schlüssel>" http://127.0.0.1:11124/api/v2/health/overview/ | head -c 300
```

Neue Dateien: `websuite/api/health_detail.py`, `server_health.py`, `redact.py`, `views_health.py`,
dazu `urls.py`. Der Dienst ruft `docker`, `systemctl` und `journalctl` auf (ohne Shell, mit Frist);
er läuft schon als root, Rechte braucht es keine neuen.

## Aktualisieren für Server 0.1.5 (Cockpit, Daten aus dem System, Protokoll)

Ohne Update fehlen auf der Seite „Gesundheit“ Verlauf, Platten, Dienste und Updates (sie sagt, dass
die Erweiterung zu alt ist); Terminal und Protokoll melden dasselbe.

```bash
# als root auf dem Server, mit dem Hilfsprogramm aus products/websuite/docker/host/
websuite-host ext-install /pfad/zum/repository        # oder das Archiv .tar.gz
systemctl restart libreworkspace-modulstack-ext
curl -s -H "Authorization: Bearer <schlüssel>" http://127.0.0.1:11124/api/v2/health/system/ | head -c 300
```

Von Hand wie oben: `cp -r modules/libreworkspace/server/websuite /usr/lib/libre-workspace-modulstack/`.
Neue Dateien: `system_health.py`, `pcp_history.py`, `protocol.py`, `views_protocol.py`, `forwarding.py`, dazu
`views_health.py`, `urls.py`, `redact.py`. Gelesen wird mit `smartctl`, `lvs`, `apt`, `systemctl`,
`pmrep`, `journalctl`, `ausearch`, `sudoreplay` (ohne Shell, mit Frist) - was fehlt, heißt „nicht
verfügbar“. Cockpit, PCP und das Protokoll richtet `websuite-host cockpit` bzw. `websuite-host
protokoll` ein, die Weitergabe `websuite-host protokoll --weiterleiten` (`products/websuite/docker/README.md`).

## WebSuite in Docker auf demselben Server

Die Erweiterung hört dann zusätzlich auf der Docker-Brücke (`MODULSTACK_EXT_BIND_DOCKER`, etwa
`172.17.0.1`) – nur Container auf diesem Server erreichen sie, jeder Aufruf braucht den Schlüssel.
Einrichten mit `websuite-host setup` (`products/websuite/docker/host/`) oder von Hand, siehe
`products/websuite/docker/README.md`, „Erweiterung für Libre Workspace“.

## Tests

In der Entwicklungs-VM, aus diesem Ordner:

```bash
set -a; . /etc/libre-workspace/portal/portal.conf; set +a
export PYTHONPATH=/usr/lib/libre-workspace/portal PYTHONDONTWRITEBYTECODE=1
. /var/lib/libre-workspace/portal/venv/bin/activate
python -m django test websuite --settings=websuite.settings                                   # 421
python -m django test websuite.api.tests.test_service --settings=websuite.settings_service    # 7
python -m django test websuite.api.tests.test_ai_credentials --settings=websuite.settings_service  # 9
python -m django test websuite.api.tests.test_health_detail --settings=websuite.settings           # 25
python -m django test websuite.api.tests.test_system_data --settings=websuite.settings             # 23
python -m django test websuite.api.tests.test_forwarding --settings=websuite.settings              # 9
```

`test_health_detail`, `test_system_data` und `test_forwarding` brauchen weder Docker noch systemd, smartctl, apt, PCP
oder auditd, rsyslog (alles gemockt) und liefen für 0.1.3 und 0.1.5 außerhalb der VM mit einer nachgebauten
`lac.settings` (Django, DRF, `idm.permissions` als Attrappe; Einstellungen nur mit den Apps
`websuite` und `websuite.api`).

`test_app_portal…test_the_queued_task_is_named_after_the_app_and_the_action` scheitert
gelegentlich in der Gesamtsuite und ist allein grün. Die Ursache ist noch offen.
