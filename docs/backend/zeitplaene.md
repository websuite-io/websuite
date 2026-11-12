# Zeitpläne

Aufgaben, die ein Modul regelmässig laufen lässt — den Abgleich mit NocoDB, später Kennzahlen
aus Umami oder Werbekonten. Der Core startet sie mit einem eigenen Dienst, **auch wenn niemand
die App offen hat**. Vorher fragten die Seiten des CRM `/api/crm/tick`; ohne Besuch lief nichts.

## Teile

| Wo | Was |
|---|---|
| `core/backend/registry/__init__.py` | `Schedule`, `register_schedule()` — die Aufgaben melden Module an |
| `core/backend/platform/schedules.py` | fällig, Sperre, letzter Lauf, `run_due()`, `launch()` |
| `core/backend/platform/management/commands/run_schedules.py` | der Dienst |
| `core/backend/platform/modules_api.py` | `schedules` je Modul in `/api/modules`, `POST /api/modules/{modul}/schedules/{name}/run` |
| `core/frontend/platform/ModuleScheduleRow.svelte` | die Zeile in Einstellungen → Module |

## Eine Aufgabe anmelden

Im `ready()` des Moduls:

```python
register_schedule(
    "crm.nocodb_sync",                  # eindeutig, üblich <modul>.<aufgabe>
    label="crm.schedule.nocodbSync",    # Schlüssel für t()
    every=interval_minutes,             # Minuten - Zahl oder Funktion; 0 = nur von Hand
    job=sync,                           # erledigt die Arbeit, gibt einen kurzen Text zurück
    module="crm",
)
```

- `every` als Funktion, wenn das Modul den Abstand einstellbar macht (das CRM liest
  `interval_minutes` aus seinen NocoDB-Einstellungen).
- `job()` läuft im Prozess des Dienstes, mit Django und Datenbank. Eine Ausnahme wird als
  Fehler festgehalten und hält die anderen Aufgaben nicht auf.
- Ist das Modul abgeschaltet, läuft seine Aufgabe nicht.

## Der Dienst

```bash
manage.py run_schedules              # einmal, was fällig ist (systemd-Timer je Minute)
manage.py run_schedules --loop       # weiterlaufen, jede Minute nachsehen
manage.py run_schedules --only NAME  # diese Aufgabe, fällig oder nicht
```

`./dev.sh` startet `--loop` neben Django. Auf dem Server aus [Core 1.1](../roadmap/v1-1/index.md) wird es ein
systemd-Dienst bzw. eine Schleife im Container.

## Stand und Sperre

Je Aufgabe zwei Dateien unter `DATA_DIR/schedules/`:

- `<name>.json` — der letzte Lauf: `state` (`running`, `done`, `failed`), `started_at`,
  `finished_at`, `result` oder `error`, `by` (`zeitplan` oder das Konto).
- `<name>.lock` — die Sperre (`flock`). Starten Schleife und „Jetzt ausführen“ dieselbe Aufgabe
  zugleich, läuft sie einmal. Stirbt der Prozess, gibt das System die Sperre frei; ein
  `running` ohne Sperre gilt als „unterbrochen“.

Fällig ist eine Aufgabe, wenn ihr letzter **Start** mindestens `every` Minuten her ist.

## In den Einstellungen

Unter **Einstellungen → Module** stehen die Aufgaben unter ihrem Modul, wie die Erweiterungen:
Name, wie oft, der letzte Lauf als Punkt (grün, rot, grau; Zeit, Ergebnis oder Fehler im
Tooltip) und ein Knopf „Jetzt ausführen“. Sehen und starten nur Administratoren; gestartet wird
in einem eigenen Prozess (`run_schedules --only`), die Seite fragt nach, bis der Lauf fertig ist.

## Dienste mit langer Laufzeit (Core 1.3.8)

Was eine Verbindung halten muss (IMAP `IDLE` in Mail, später Websockets), ist kein Zeitplan, sondern ein
**Dienst**:

```python
from core.backend.registry import register_service

def idle(stop):              # stop: threading.Event
    while not stop.is_set():
        ...                  # arbeiten; warten mit stop.wait(sekunden), nie mit sleep
register_service("mail.idle", idle, label="mail.idle.service", module="mail")
```

Betreut wird er vom selben Prozess wie die Zeitpläne (`run_schedules --loop`; systemd `modulstack-schedules`,
im Container `websuite-scheduler`) in einem eigenen Faden (`platform/services.py`): er läuft, solange sein Modul
an ist, hält an, wenn es aus ist, und startet nach einem Absturz neu – nach 5 s, dann länger, höchstens alle
5 Minuten. Beim Beenden (SIGTERM) bekommt jeder Dienst `stop` und hat 10 s. Der Stand steht in
`DATA_DIR/services.json` (läuft, wartet, Neustarts, letzter Fehler nur als Art, ohne Einzelheiten).

