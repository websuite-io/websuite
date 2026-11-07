# Inbetriebnahme: Server, Caddy, PostgreSQL

Stand: 3. Oktober 2026. Letzter Commit `215639f` („Aufnahmen liessen sich gar nicht speichern").


!!! warning "Pfade aus der Zeit vor dem Umbau"

    Dieser Plan entstand, bevor der Code nach dem [White Paper](../../index.md#ordnerstruktur)
    umzog. Die Dateien und Befehle darin nennen die alten Orte. Beim Umsetzen gilt:

    | Im Plan | Heute |
    |---|---|
    | `backend/` (Django-Projekt, `manage.py`) | `core/backend/` und `modules/*/backend/`; `manage.py` in `core/backend/` |
    | `backend/.venv` | `.venv` an der Wurzel |
    | `backend/requirements.txt` | `core/backend/requirements.txt` |
    | `backend/media`, `backend/*.sqlite3*` | `core/data/media`, `core/data/*.sqlite3*` (oder `MODULSTACK_DATA_DIR`) |
    | `modulstack_api.settings` | `core.backend.config.settings` |
    | `build/` (das Frontend) | `build/app/` |

---

## Warum dieses Dokument

Ohne HTTPS gibt kein Browser Kamera oder Mikrofon frei. Video, Handy und die Lead-Liste mit
Anruf-Knopf hängen deshalb **alle** an einem erreichbaren Server — er ist nicht das Ziel,
sondern der Riegel davor.

Entschieden: **eigener Server und Domain (beides vorhanden), Docker Compose, PostgreSQL von
Anfang an, Caddy davor.**

Alles unten ist am laufenden System geprüft, nicht vermutet. Wo etwas nicht belegt werden
konnte, steht es ausdrücklich dabei.

---

## 1. Zuerst: zwei Minuten, ohne Server

Beweist den Aufnahme-Fix, bevor irgendetwas aufgesetzt wird. Über `localhost` ist der Secure
Context erfüllt, das Mikrofon also frei.

```sh
pkill -f "manage.py runserver"; pkill -f "vite dev"
./dev.sh            # wendet dabei Migration 0008 an
```

**Migration 0008 ist noch nicht angewendet.** Der Fix liegt im Code, in `db.sqlite3` steht
`scripts_recording.section_id` aber noch `NOT NULL`. `dev.sh:54-55` ruft `migrate`, aber
`dev.sh:29-35` bricht vorher ab, solange Port 8000 oder 5173 belegt ist — deshalb die beiden
`pkill`.

Dann öffnen:

```
/scripts/5c290e1f-74bd-47e1-b9ee-902beae1ba17/audio-practice
```

Das ist **PVC Script**, 6 Abschnitte. Aufnehmen, speichern, und die Aufnahme in der Liste auf
der Skript-Übersicht wiederfinden.

**Nicht** `33204041-9acd-4401-b74f-13808ad75c53` („Neues Skript") nehmen: null Abschnitte, die
Seite meldet dann „Skript oder Abschnitte nicht gefunden" (`audio-practice/+page.svelte:860`)
und das sieht nach einem Fehler aus, ist aber nur ein leeres Skript.

---

## 2. Warum der Server nötig ist: vier getrennte Sperren

Zwischen Rechner und Handy liegen vier Hürden, nicht eine. Der Login kommt durch alle vier
durch — deshalb fühlt sich alles funktionierend an, bis zum ersten Speichern.

| # | Wer sperrt | Regel | Fehlerbild |
|---|---|---|---|
| 1 | **Vite** | `server.allowedHosts` nicht gesetzt; erlaubt sind nur IP-Literale und `*.localhost` | `Blocked request. This host is not allowed.` |
| 2 | **Django** | `ALLOWED_HOSTS = []` wird bei `DEBUG=True` zu genau `[".localhost", "127.0.0.1", "[::1]"]` erweitert (`django/http/request.py:194-197`) | `400 Invalid HTTP_HOST header` |
| 3 | **CSRF-Origin** | `good_origin = ("https" if request.is_secure() else "http") + "://" + host` (`django/middleware/csrf.py:271-283`). Ohne `SECURE_PROXY_SSL_HEADER` ist `is_secure()` **falsch** → erwartet `http://domain`, bekommt `https://domain` | `403 {"detail":"CSRF check Failed"}` bei **jedem** Schreibvorgang |
| 4 | — | Der Login verdeckt 3, weil `core/auth_api.py:13` ihn mit `auth=None` anmeldet und ninja alle Views `csrf_exempt` macht | Anmelden geht, Laden geht, Speichern nicht |

Dazu: `vite.config.ts:11-14` setzt bei beiden Proxy-Regeln ausdrücklich `changeOrigin: false`.
Django sieht also genau den Hostnamen, den das Handy in die Adresszeile getippt hat. Das ist in
der Entwicklung gewollt (ein Ursprung, kein CORS) und genau der Grund, warum 1 und 2 brechen.

Nachgerechnet mit `RequestFactory`, gültiges Cookie/Token-Paar, nur die Origin variiert:

| Host | Origin | `ALLOWED_HOSTS` | Ergebnis |
|---|---|---|---|
| `localhost:5173` | `http://localhost:5173` | `[]` | OK |
| `mac.x.ts.net` | `https://mac.x.ts.net` | `[]` | 403 |
| `mac.x.ts.net` | `https://mac.x.ts.net` | `['*']` | **403** |
| `mac.x.ts.net` | `http://mac.x.ts.net` | `['*']` | OK |
| `mac.x.ts.net` | `https://mac.x.ts.net` | `['*']` + `CSRF_TRUSTED_ORIGINS` | OK |

**`ALLOWED_HOSTS` allein reicht nicht.** Es braucht `CSRF_TRUSTED_ORIGINS` **oder**
`SECURE_PROXY_SSL_HEADER` — im Plan unten beides.

---

## 3. Zwei Befunde, die den Entwurf bestimmen

### Django kann keine Byte-Ranges. Überhaupt nicht.

`grep -rn "HTTP_RANGE\|Accept-Ranges"` über das ganze Django-Paket: **null Treffer**.
`FileResponse.set_headers` (`django/http/response.py:582-610`) liefert immer die vollständige
Datei mit Status 200.

Folge für das Ziel: der Rückfallpfad in `scripts/media.py:160-163`, bei dem Django die
Mediendateien selbst streamt, **kann auf dem iPhone kein Video abspielen** — iOS Safari verlangt
für `<video>` 206-Antworten — und Spulen funktioniert in keinem Browser.

Die X-Accel-Falle und das Handy-Ziel haben damit **dieselbe Lösung**: die Bytes müssen von Caddy
kommen. `media.py:151-155` sendet `X-Accel-Redirect` (nginx-Semantik). Caddy kennt den Kopf
nicht von selbst, hat aber ein Gegenstück: `reverse_proxy` → `handle_response` mit
Antwort-Matcher. Dann liefert Caddys `file_server` (Go `http.ServeContent`) 206 und Range.

### Eine Zeile kostet 200 MB Arbeitsspeicher pro Aufnahme

`scripts/media.py:110`:

```python
recording.file.save(path, ContentFile(file.read()), save=False)
```

`file.read()` holt die ganze Datei in den Speicher, und `ContentFile` wirft den temporären Pfad
weg. Richtig:

```python
recording.file.save(path, file, save=False)
```

`UploadedFile` **ist** eine `File`. `FileSystemStorage._save` prüft dann
`hasattr(content, "temporary_file_path")` und macht ein `file_move_safe` statt eines
Kopiervorgangs (`django/core/files/storage/filesystem.py:93-98`) — auf demselben Dateisystem ein
`os.rename`, null Bytes kopiert. Bedarf pro Upload fällt von „200 MB RAM + 200 MB temporär +
200 MB endgültig" auf „200 MB endgültig".

`media.py:68` (Word-Dateien) kann bleiben: dort sind 5 MB die Obergrenze.

### Nebenbei: der 200-MB-Upload geht durch

`DATA_UPLOAD_MAX_MEMORY_SIZE` (2,5 MB) begrenzt bei multipart **nur die Datenfelder, nicht die
Datei**. Belegstelle: `django/http/multipartparser.py` zählt `num_bytes_read` ausschliesslich im
Zweig `if item_type == FIELD:` (Zeilen 222, 232, 239, 243) und prüft dort (245-250). Der
Dateizweig ab Zeile 256 prüft nur `DATA_UPLOAD_MAX_NUMBER_FILES` (100).

`FILE_UPLOAD_MAX_MEMORY_SIZE` entscheidet etwas anderes: Speicher oder Platte
(`django/core/files/uploadhandler.py:216-223`). Bei 200 MB übernimmt der
`TemporaryFileUploadHandler`. **Nicht erhöhen** — das holte das Video in den RAM.

---

## 4. Die Dateien

### `compose.yaml`

```yaml
name: modulstack

services:
  db:
    image: postgres:18-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      # Ausdrücklich: postgres:18 hat das Vorgabe-Datenverzeichnis verschoben.
      # Ein eigener Unterordner ist über Hauptversionen stabil.
      PGDATA: /var/lib/postgresql/data/pgdata
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks: [data]
    # Kein `ports:` - Docker schreibt eigene iptables-Regeln und würde Postgres
    # an der ufw vorbei ins Internet stellen.
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 20
      start_period: 30s

  api:
    build:
      context: ./backend
    restart: unless-stopped
    env_file: [.env]
    environment:
      MODULSTACK_ENV: prod
      POSTGRES_HOST: db
    volumes:
      - media:/srv/media
      - static:/srv/static
    networks: [data, edge]
    depends_on:
      db:
        condition: service_healthy   # sonst scheitert `migrate` beim ersten Start

  web:
    build:
      context: .
      dockerfile: Dockerfile.web
    restart: unless-stopped
    env_file: [.env]
    ports:
      - "80:80"        # Let's Encrypt HTTP-01 und die Weiterleitung auf https
      - "443:443"
      - "443:443/udp"  # HTTP/3 - auf Mobilfunk der spürbarste Posten
    volumes:
      - caddy_data:/data        # DIE Zertifikate. Verlieren = neu ausstellen = Ratenlimit.
      - caddy_config:/config
      - media:/srv/protected-media:ro
      - static:/srv/static:ro
    networks: [edge]
    depends_on:
      api:
        condition: service_started
      # Ausdrücklich NICHT service_healthy: kommt Django nicht hoch, willst du
      # trotzdem TLS und eine 502 sehen statt einer Zertifikatswarnung, die
      # nichts über die Ursache sagt.

volumes:
  pgdata:
  media:
  static:
  caddy_data:
  caddy_config:

networks:
  edge:
  data:
    internal: true   # Caddy erreicht die Datenbank nicht, api beides.
```

**Warum das Frontend im Image und nicht in einem Volume:** `build/` steht in `.gitignore` und
müsste auf dem Server ohnehin entstehen. Ein named volume legte dagegen den *alten* Stand über
das neue Image — und das merkt man nicht sofort, sondern eine Woche später an einer halb
aktuellen App.

### `.env` — von Hand anlegen, bleibt aus dem Git

```sh
DOMAIN=modulstack.deine-domain.de
ACME_EMAIL=<deine-mail>          # ← selbst eintragen: geht an Let's Encrypt

POSTGRES_DB=modulstack
POSTGRES_USER=modulstack
POSTGRES_PASSWORD=<openssl rand -base64 32>

DJANGO_SECRET_KEY=<python3 -c 'import secrets;print(secrets.token_urlsafe(64))'>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=modulstack.deine-domain.de
DJANGO_CSRF_TRUSTED_ORIGINS=https://modulstack.deine-domain.de
DJANGO_TIME_ZONE=Europe/Berlin
```

`chmod 600 .env`.

### `backend/Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# tzdata, weil TIME_ZONE='Europe/Berlin' ohne Zonendateien nicht beim Start
# umfällt, sondern erst beim ersten localtime() - mit ZoneInfoNotFoundError
# aus einer Seite heraus. Djangos eigene Prüfung springt nur an, WENN
# /usr/share/zoneinfo existiert; fehlt der Ordner ganz, schweigt sie.
# libpq braucht es NICHT: psycopg[binary] bringt sie im Rad mit.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tzdata \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app
WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY --chown=app:app . /app
RUN chmod +x /app/docker-entrypoint.sh

# Die Mountpunkte im Image anlegen und app übergeben. Ein neu erzeugtes Volume
# übernimmt Inhalt und Eigentümer aus dem Image - fehlt diese Zeile, gehören
# /srv/media und /srv/static root und der erste Upload scheitert.
# .upload-tmp liegt BEWUSST unter /srv/media: dasselbe Dateisystem, deshalb
# wird aus dem Speichern ein os.rename statt eines Kopiervorgangs.
RUN mkdir -p /srv/media/.upload-tmp /srv/static && chown -R app:app /srv

USER app

ENV DJANGO_STATIC_ROOT=/srv/static \
    DJANGO_MEDIA_ROOT=/srv/media \
    DJANGO_FILE_UPLOAD_TEMP_DIR=/srv/media/.upload-tmp

EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
```

### `backend/docker-entrypoint.sh`

```sh
#!/bin/sh
set -eu

mkdir -p "$DJANGO_FILE_UPLOAD_TEMP_DIR"

echo "→ Migrationen"
python manage.py migrate --no-input

# Ohne das ist /admin ab DEBUG=0 eine unformatierte HTML-Wüste: der
# staticfiles-Finder liefert nur im Entwicklungsserver, und STATIC_ROOT war
# bis heute überhaupt nicht gesetzt.
echo "→ Statics einsammeln"
python manage.py collectstatic --no-input --clear

# Nur ausgeben, nicht abbrechen: --deploy warnt über SSL-Redirect und HSTS,
# und genau die macht Caddy.
python manage.py check --deploy || true

exec gunicorn modulstack_api.wsgi:application \
  --bind 0.0.0.0:8000 \
  --worker-class gthread --workers 2 --threads 8 \
  --timeout 120 --graceful-timeout 30 --keep-alive 5 \
  --forwarded-allow-ips '*' \
  --access-logfile - --error-logfile - \
  --access-logformat '%(h)s %(m)s %(U)s -> %(s)s %(b)sB %(M)sms xfp=%({x-forwarded-proto}i)s'
```

**Warum `gthread` und nicht uvicorn, nicht `sync`:**

1. **Gegen ASGI:** `django/core/handlers/asgi.py:239-243` liest den **ganzen** Anfragekörper in
   eine `SpooledTemporaryFile`, *bevor* die View läuft. Ein 200-MB-Video würde erst komplett
   gepuffert, dann vom `MultiPartParser` in eine **zweite** temporäre Datei geparst — 400 MB
   Schreiblast pro Aufnahme. Unter WSGI ist `wsgi.input` der Socket, die Datei wird einmal
   geschrieben.
2. **Gegen `sync`:** aus der gunicorn-Doku zu `timeout`: „For the non-sync worker classes, this
   means that the worker process is still communicating and is not tied to the length of time
   required to handle a single request." Ein `sync`-Worker, der 200 MB über Mobilfunk streamt,
   wird nach `--timeout` vom Arbiter erschossen — mitten im Video, mitten in der Sicherung.
3. Die App hat **keine einzige `async def`**, und `WSGI_APPLICATION` zeigt auf `wsgi`.

**Das `xfp=` im Logformat ist kein Schmuck.** Es ist der Beweis, dass Caddy
`X-Forwarded-Proto` schickt — `docker compose logs api` zeigt es bei jeder Anfrage.

**`--forwarded-allow-ips '*'`:** gunicorns Vorgabe ist `127.0.0.1`, der Gegenüber ist aber
Caddys Container-IP. Ohne das setzt gunicorn `wsgi.url_scheme` nicht auf https — eine **zweite,
unabhängige** Ursache für denselben 403. Unbedenklich, weil der einzige Weg zu gunicorn über
Caddy im internen Netz führt (kein `ports:` am `api`-Dienst).

### `Dockerfile.web`

```dockerfile
# syntax=docker/dockerfile:1
FROM node:26-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM caddy:2-alpine
COPY --from=build /app/build /srv/app
COPY Caddyfile /etc/caddy/Caddyfile
```

Zwei Hinweise: dieser Mac ist arm64, ein üblicher VPS x86 — baut man lokal, dann
`docker build --platform linux/amd64`. Und der Vite-Build mit Monaco plus transformers braucht
Luft; unter 2 GB RAM auf dem Server lieber lokal bauen und
`docker save modulstack-web | ssh server docker load`.

### `Caddyfile`

```caddyfile
{
	email {$ACME_EMAIL}
}

{$DOMAIN} {
	encode zstd gzip

	# --- Djangos eigene Statics (nur /admin braucht sie) ---
	handle /static/* {
		root * /srv
		file_server
	}

	# --- Die API, samt X-Accel für Caddy ---
	handle /api/* {
		# Djangos eigene Grenze (MAX_RECORDING_BYTES) greift erst, wenn die
		# 200 MB schon durch sind - file.size steht erst nach dem Parsen fest
		# (media.py:88). Hier fällt eine zu grosse Aufnahme früh mit 413.
		# NUR auf dem Upload: /api/account/import nimmt ein ZIP mit allen
		# Aufnahmen und darf Gigabyte gross sein.
		@upload path /api/media/upload
		request_body @upload {
			max_size 220MB
		}

		reverse_proxy api:8000 {
			# Das Caddy-Gegenstück zu nginx' X-Accel-Redirect: Django prüft
			# Besitz und nennt die Datei, Caddy liefert die Bytes - und zwar
			# mit 206 bei einer Range-Anfrage, was Django gar nicht kann.
			@accel header X-Accel-Redirect *
			handle_response @accel {
				rewrite * {rp.header.X-Accel-Redirect}
				root * /srv
				file_server
			}
		}
	}

	handle /admin/* {
		reverse_proxy api:8000
	}

	# --- Die gebauten Dateien: KEIN Rückfall auf index.html ---
	# Ein fehlender Chunk muss 404 sein. Antwortete hier die Hülle, bekäme der
	# Browser HTML mit JS-Erwartung ("Expected a JavaScript module").
	handle /_app/* {
		root * /srv/app

		@immutable path /_app/immutable/*
		header @immutable Cache-Control "public, max-age=31536000, immutable"

		# Ausdrücklich, statt sich auf die MIME-Tabelle des Images zu
		# verlassen: onnxruntime lädt die 26-MB-Datei mit
		# instantiateStreaming, und das verlangt exakt application/wasm.
		@wasm path *.wasm
		header @wasm Content-Type application/wasm

		file_server {
			precompressed br gzip
		}
	}

	# --- Alles andere: die Hülle ---
	handle {
		root * /srv/app
		header /index.html Cache-Control "no-cache"
		try_files {path} /index.html
		file_server {
			precompressed br gzip
		}
	}
}
```

**Caddy setzt `X-Forwarded-Proto` von selbst** — `reverse_proxy` setzt `X-Forwarded-For`,
`-Proto` und `-Host` ohne Zutun. Das konnte hier nicht aus einer Datei belegt werden (Caddy
liegt im Projekt nirgends); der Beweis steht im gunicorn-Logformat.

**Caddy hat keine Vorgabe-Grenze für die Rumpfgrösse** — `request_body { max_size }` ist
opt-in. 200-MB-Uploads gehen also ohne Zutun durch.

> **Die eine Unsicherheit:** `@accel header X-Accel-Redirect *` als Antwort-Matcher und
> `{rp.header.X-Accel-Redirect}` sind dokumentierte Caddy-v2-Formen, aber **nicht gegen ein
> laufendes Caddy geprüft**. Vorgehen:
> `docker compose exec web caddy validate --config /etc/caddy/Caddyfile`, dann die Range-Probe
> aus Abschnitt 8. **Rückfall:** `MODULSTACK_USE_X_ACCEL=0` in `.env` — dann streamt Django
> selbst; Herunterladen funktioniert, Abspielen auf dem iPhone und Spulen nicht. Nächster
> Schritt wäre dann Range in `media.py` (rund 30 Zeilen plus Test), nicht Caddy weiter biegen.

### `.dockerignore` — nicht optional

Der Kontext ist sonst **987 MB**: 804 MB `node_modules`, 87 MB `backend/.venv` (mit
macOS-arm64-Binärdateien, die in einem Linux-Image aktiv schaden), 34 MB `build`, vier
SQLite-Kopien.

```
# .dockerignore (Wurzel, für Dockerfile.web)
node_modules
build
.svelte-kit
.git
backend/.venv
backend/media
backend/*.sqlite3*
.env
```

```
# backend/.dockerignore
.venv
media
*.sqlite3
*.sqlite3.*
__pycache__
.pytest_cache
requirements-dev.txt
test_*.py
```

---

## 5. `settings.py`: ein Schalter, nicht acht

`MODULSTACK_ENV` mit `dev` als Vorgabe. **`dev.sh` bleibt damit ohne jede `.env` genau so
lauffähig wie heute** — SQLite, `DEBUG=True`, Kekse ohne `Secure`, kein X-Accel. Die einzige
sichtbare Änderung lokal ist die Zeitzone in `/admin`, und ein `staticfiles/`-Ordner, sobald
jemand `collectstatic` tippt (gehört in `.gitignore`).

```python
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

def env(name, default=None):
    return os.environ.get(name, default)

def env_bool(name, default):
    raw = os.environ.get(name)
    return default if raw is None else raw.strip().lower() in {"1", "true", "yes", "on"}

def env_list(name):
    return [item.strip() for item in env(name, "").split(",") if item.strip()]

PRODUCTION = env("MODULSTACK_ENV", "dev") == "prod"

#: Der Schlüssel aus dem Quelltext. Er liegt im Git und ist damit kein Geheimnis
#: mehr; er bleibt nur als Entwicklungsvorgabe stehen.
DEV_SECRET_KEY = "django-insecure-cu&&vq6z%=orpu)4f2aq9^()c3#4*zfq1n$0u78nsiz*l@ym30"
SECRET_KEY = env("DJANGO_SECRET_KEY", DEV_SECRET_KEY)

DEBUG = env_bool("DJANGO_DEBUG", not PRODUCTION)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

if PRODUCTION:
    # Diese drei Zeilen sind das Wertvollste in der Datei: sie machen aus einem
    # stillen 403 beim ersten Speichern einen Startfehler mit einem Satz, der
    # sagt, was fehlt.
    if SECRET_KEY == DEV_SECRET_KEY:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY fehlt. Der Entwicklungsschlüssel liegt im Git."
        )
    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS fehlt.")
    if not CSRF_TRUSTED_ORIGINS:
        raise ImproperlyConfigured(
            "DJANGO_CSRF_TRUSTED_ORIGINS fehlt - z.B. 'https://deine.domain'. "
            "Ohne diesen Wert geht die Anmeldung durch und JEDER "
            "Schreibvorgang antwortet mit 403 'CSRF check Failed'."
        )

    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER"),
            "PASSWORD": env("POSTGRES_PASSWORD"),
            "HOST": env("POSTGRES_HOST", "db"),
            "PORT": env("POSTGRES_PORT", "5432"),
            # Dauerhafte Verbindungen, aber mit Prüfung: ohne
            # CONN_HEALTH_CHECKS kostet jeder Neustart der Datenbank eine
            # fehlgeschlagene Anfrage pro Thread.
            "CONN_MAX_AGE": int(env("DJANGO_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# USE_TZ bleibt True, gespeichert wird weiter in UTC. TIME_ZONE wirkt nur auf
# die Anzeige - der Wechsel schreibt KEINE Daten um.
TIME_ZONE = env("DJANGO_TIME_ZONE", "Europe/Berlin")

STATIC_URL = "static/"
# Fehlte bisher ganz. Ohne das bricht collectstatic ab, und /admin kommt ab
# DEBUG=0 ohne jedes CSS.
STATIC_ROOT = Path(env("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles"))
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))
FILE_UPLOAD_TEMP_DIR = env("DJANGO_FILE_UPLOAD_TEMP_DIR")

# Im Betrieb nennt Django die Datei nur, Caddy liefert sie - und liefert dabei
# Byte-Ranges, die Django gar nicht kann.
USE_X_ACCEL_REDIRECT = env_bool("MODULSTACK_USE_X_ACCEL", PRODUCTION)
```

### Was **nicht** angefasst werden darf

| Stelle | Wert | Warum |
|---|---|---|
| `settings.py:157` | `CSRF_COOKIE_HTTPONLY = False` | **Absicht.** `src/lib/api/csrf.ts:17` liest den Keks mit `document.cookie`. Auf `True` liefert `csrfToken()` einen Leerstring und jeder Schreibvorgang endet in 403 |
| `:154-155` | `SAMESITE = 'Lax'` | Richtig für eine Anwendung auf einem Ursprung |
| `:112` | `LANGUAGE_CODE = 'de'` | Die Passwortregeln werden in `scripts/account.py:62-64` wörtlich in die Oberfläche gereicht |
| `:146` | `MAX_RECORDING_BYTES = 200 MB` | Caddys Grenze muss **darüber** liegen, sonst sieht der Nutzer eine nackte 413 statt des deutschen Satzes aus `media.py:90` |
| `:141` | `MEDIA_URL = '/media/'` | Bleibt **ungenutzt**. Keine Caddy-Route darauf bauen — das machte jede Aufnahme öffentlich und umginge die Besitzprüfung in `media.py:147-149` |
| `:35-42` | `INSTALLED_APPS`-Reihenfolge | `core` vor `scripts`; die Registry hängt an `AppConfig.ready()` |
| `:70` | `WSGI_APPLICATION` | Bleibt. `asgi.py` liegt daneben und wird nicht benutzt |
| — | `USE_TZ = True` | Nie anfassen |

### `svelte.config.js`

`precompress: false` → **`true`**. SvelteKit packt dann `.wasm` mit
(`@sveltejs/kit/src/core/adapt/builder.js:22` listet `.wasm` ausdrücklich), mit Brotli auf
Höchststufe (`builder.js:296-311`). Die 26-MB-Datei wird **einmal beim Bauen** gepackt statt bei
jeder Anfrage.

### `requirements`

`core/backend/requirements.txt` ergänzen:
```
gunicorn==23.0.0
psycopg[binary]==3.2.*
```

`backend/requirements-dev.txt` neu, `pytest*` wandert dorthin:
```
-r requirements.txt
pytest==9.1.1
pytest-django==4.14.0
```

> **Vor dem Bauen prüfen**, ob es ein cp314-Rad gibt:
> ```sh
> docker run --rm python:3.14-slim pip download --no-deps -d /tmp 'psycopg[binary]' | tail -3
> ```
> Kommt eine `…cp314…manylinux….whl` — gut. Kommt nur ein `.tar.gz`: `FROM python:3.13-slim`
> (nichts im Code braucht 3.14) oder `libpq-dev` plus `gcc` und `psycopg[c]`.

---

## 6. PostgreSQL

**Im Code ist nichts SQLite-abhängig.** Geprüft, nicht vermutet: `grep` über `core`, `scripts`,
`modulstack_api` nach `icontains|iexact|__contains|extra(|RawSQL|raw(|cursor()|sqlite` findet nur
die `ENGINE`-Zeile selbst.

- **`JSONField`** (`core/models.py:85,130`; `scripts/models.py:25,76,85,154,384`) wird `jsonb`
  und wird **nirgends gefiltert** — `db_api.py:98-104` kennt nur `eq` und `in`. Zwei
  Nebenwirkungen von `jsonb`: Schlüsselreihenfolge wird nicht erhalten, ` ` ist verboten.
  Für `theme`, `snapshot`, `tags`, `key_words` ohne Belang.
- **`UUIDField`** als Primärschlüssel wird native `uuid`. Kein Unterschied im Verhalten.
- **Längengrenzen** sind die echte Verhaltensänderung: SQLite erzwingt `varchar(n)` **gar
  nicht**, Postgres schon. Jede Zeichenspalte gegen ihre Grenze gemessen — nichts läuft über.
  Engste: `scripts_scriptfile.file` **99 von 100**, `default_grading` und `grading` 8/8,
  `channel` 6/6. Alles aus `choices`, also fest.
- **`RunPython` in `0007_usersettings_to_core.py`** baut auf keiner SQLite-Eigenheit
  (`apps.get_model`, `update_or_create`, `.iterator()`, `filter().update()`). Auf einer frischen
  Datenbank laufen alle 26 Migrationen linear durch und `nach_core` findet null Zeilen.
- **Die eine echte Änderung:** auf Postgres vergiftet eine fehlgeschlagene Anweisung die offene
  Transaktion; jede weitere Abfrage scheitert mit `InFailedSqlTransaction`. Im Betrieb harmlos
  (Autocommit), in der Testreihe nicht — siehe Abschnitt 7.
- **Sortierung:** `postgres:*-alpine` kann `de_DE.UTF-8` nicht, `C.UTF-8` sortiert „Ä" hinter
  „Z". Nur sichtbar bei `?order=title.asc`. Falls das störte: `postgres:18` (Debian) und
  `POSTGRES_INITDB_ARGS: "--locale=de_DE.UTF-8"`. **Die Entscheidung fällt beim `initdb`** und
  lässt sich nachher nur mit Dump und Restore ändern.

### Der Datenumzug

Bestand heute: 1 Benutzer, 1 `UserSettings`, 1 `ModuleSettings`, 3 Skripte, 19 Abschnitte,
16 Zweige, 12 Fortschritte, **62 Versuche**, 6 Vortragsläufe, 1 Version, 1 Datei,
**0 Aufnahmen**.

```sh
cd backend
./.venv/bin/python manage.py migrate --no-input      # 0008 fehlt noch
./.venv/bin/python manage.py dumpdata \
  --exclude contenttypes \
  --exclude auth.permission \
  --exclude sessions.session \
  --exclude admin.logentry \
  --indent 2 --output ../umzug.json
```

**Warum diese Flaggen und nicht `--natural-foreign --natural-primary`:**

- `contenttypes` und `auth.permission` legt `migrate` auf der neuen Datenbank **selbst** an; ein
  Dump derselben Zeilen kollidiert auf dem Unique-Index. Ausschliessen statt lösen.
- Danach gibt es **keinen** Fremdschlüssel auf `contenttype` oder `permission` mehr im Dump
  (`admin.logentry` ist draussen, `auth_user_groups` und `_user_permissions` haben 0 Zeilen) —
  der Grund für natürliche Schlüssel entfällt.
- `--natural-primary` wäre hier **gefährlich**: es lässt den Primärschlüssel von `auth.User`
  weg, der Benutzer bekäme eine neue Auto-ID. `core_usersettings` hat den Benutzer-Fremdschlüssel
  aber **als** Primärschlüssel (`core/models.py:77-79`).
- **Passworthash** reist wörtlich mit (89 Zeichen, erlaubt 128) — nach dem Umzug mit
  **demselben** Passwort anmelden.
- **UUIDs und Zeitstempel** bleiben exakt: `loaddata` schreibt mit `raw=True`, und der
  Insert-Compiler überspringt dann `pre_save`
  (`django/db/models/sql/compiler.py:1767-1774`). Das ist der Vorteil gegenüber dem eingebauten
  Export, der `Script.updated_at` auf jetzt springen lässt (`backup_io.py` stellt für Skripte
  keinen Zeitstempel zurück) und das Konto selbst nicht enthält.

**Dateien:** nur `media/script-files/` ist nötig. Die 9,2 MB unter `media/recordings/` sind
Waisen aus genau dem Fehler, den `215639f` behebt.

```sh
# in einem Rutsch, mit richtigem Eigentümer - docker cp schreibt sonst als root
docker run --rm \
  -v modulstack_media:/dst \
  -v "$PWD/backend/media/script-files":/src:ro \
  alpine sh -c 'mkdir -p /dst/script-files && cp -a /src/. /dst/script-files/ && chown -R 10001:10001 /dst'
```

**Trotzdem als zweites Netz:** vorher einmal `/api/account/export?format=zip` herunterladen.
Das ist das einzige Format, das ohne Django wieder lesbar ist.

---

## 7. Tests gegen PostgreSQL

Die Datenbank kommt jetzt aus der Umgebung — der Wechsel ist **eine Variable**, es braucht kein
zweites Einstellungsmodul.

```sh
# gegen Postgres, ohne an der lokalen Entwicklung zu drehen
docker compose run --rm --no-deps \
  -e MODULSTACK_ENV=dev \
  -e POSTGRES_DB=modulstack -e POSTGRES_USER=modulstack \
  -e POSTGRES_PASSWORD=... -e POSTGRES_HOST=db \
  api pytest -q
```

`MODULSTACK_ENV=dev` absichtlich: die Startschutz-Zeilen sollen in der Testreihe nicht greifen,
die Datenbank schon.

**Erwartet: dieselbe Zahl grüner Tests, zweimal nacheinander** (der zweite Lauf findet Zustand,
der zwischen Tests überlebt).

Was erfahrungsgemäss bricht:

1. **Rechte** — pytest-django legt `test_modulstack` an und braucht `CREATEDB`. Der
   `POSTGRES_USER` aus dem Image ist Superuser, geht also.
2. **Die vergiftete Transaktion, der Hauptkandidat.** Zwei Tests provozieren absichtlich einen
   `IntegrityError` (`scripts/test_api.py:277-291` und die Doppelversion). Sie gehen
   wahrscheinlich durch, weil sie danach nur die Antwort lesen — aber sie sind **eine Zeile** von
   einem Fehlschlag entfernt: ein `assert …objects.count() == 1` dahinter platzte auf Postgres
   mit `InFailedSqlTransaction` und bliebe auf SQLite grün.
3. **38 Tests** (`test_manifest.py`, `test_registry.py`) berühren die Datenbank nicht — beim
   Vergleichen nicht mitzählen.

---

## 8. Die Schrittliste

### A — DNS, vor allem anderen

```sh
dig +short modulstack.deine-domain.de     # muss die Server-IP zeigen
```

Warten, bis das stimmt. Caddy holt über HTTP-01; zeigt der Name woandershin, scheitert es und
**Let's Encrypt zählt Fehlversuche**.

### B — Server

```sh
apt update && apt install -y docker.io docker-compose-v2 git
ufw allow 22 && ufw allow 80 && ufw allow 443 && ufw enable
```

### C — Dateien hin, `.env` anlegen

```sh
git clone <repo> /opt/modulstack && cd /opt/modulstack
# .env wie in Abschnitt 4, chmod 600
```

### D — Erster Start

```sh
docker compose build        # auf arm64-Mac: --platform linux/amd64
docker compose up -d
docker compose logs -f
```

Erwartet in dieser Reihenfolge: `db` wird gesund → `api` druckt „→ Migrationen" mit 26
angewendeten und „→ Statics einsammeln" → `web` druckt die Zertifikatsausstellung.

```sh
curl -sI https://modulstack.deine-domain.de/ | head -3    # 200, HTTP/2
```

### E — Daten hinüber, **vor** `createsuperuser`

```sh
scp umzug.json root@server:/opt/modulstack/
docker compose cp umzug.json api:/tmp/umzug.json
docker compose exec api python manage.py loaddata /tmp/umzug.json
```

Muss `Installed … object(s)` melden. **Kein `createsuperuser`** — `dustin` kommt mit, samt
Passwort und Superuser-Flagge.

Gegenprobe:

```sh
docker compose exec api python manage.py shell -c "
from django.apps import apps
for m in apps.get_models():
    n = m.objects.count()
    if n: print(f'{m._meta.label}: {n}')"
```

### F — Die fünf Proben, in dieser Reihenfolge

Jede fängt genau eine Falle.

**1. Der Proxy-Kopf.** Eine Seite aufrufen, dann:
```sh
docker compose logs api | tail -5
```
Jede Zeile muss `xfp=https` tragen. Steht dort `xfp=-` oder `xfp=http`, kommt als nächstes der
CSRF-403 — **nicht weitermachen**.

**2. Der Admin-Login — die billigste CSRF-Probe.** `https://domain/admin/` im Browser, anmelden.
Das Formular läuft durch Djangos normale `CsrfViewMiddleware` mit Origin-Prüfung, unabhängig von
ninja. Kommt die Seite **mit CSS** und der Login durch, stimmen `collectstatic`, `/static/*`,
`is_secure()` und die Origin-Prüfung in einem Rutsch.

**3. Schreiben in der App.** Anmelden, Skript öffnen, Abschnitt ändern, speichern. Erster Pfad
durch `django_auth` → `check_csrf`.

**4. Die X-Accel-Probe.**
```sh
curl -sI -b cookies.txt "https://domain/api/media/file?path=recordings/…/x.webm" | head -8
```
Erwartet: `200`, **`Content-Length` grösser 0**, `Accept-Ranges: bytes`, `ETag`. Bei
`content-length: 0` mit Status 200 ist X-Accel durchgefallen → `MODULSTACK_USE_X_ACCEL=0`,
`docker compose up -d api`.

**5. Die Range-Probe — sie entscheidet über das Handy.**
```sh
curl -sI -b cookies.txt -H 'Range: bytes=0-1' "https://domain/api/media/file?path=…" | head -3
```
**206 = Caddy liefert. 200 = Django liefert.** Nur bei 206 spielt iOS Safari das Video und lässt
dich spulen.

**6. Auf dem Handy.** `https://domain` öffnen, anmelden, Übung starten, Video aufnehmen,
speichern — und in der Aufnahmenliste **abspielen und vorspulen**. Erst damit ist es fertig.

### G — Sicherung, bevor es vergessen wird

```sh
# /etc/cron.daily/modulstack-backup
#!/bin/sh
set -eu
cd /opt/modulstack
STAMP=$(date +%F)
docker compose exec -T db pg_dump -U modulstack modulstack | gzip > /var/backups/ms-db-$STAMP.sql.gz
docker run --rm -v modulstack_media:/src:ro -v /var/backups:/dst alpine \
  tar czf /dst/ms-media-$STAMP.tar.gz -C /src .
find /var/backups -name 'ms-*' -mtime +14 -delete
```

Und einmal im Monat `/api/account/export?format=zip` auf den Mac.

---

## 9. Was schiefgeht, in der Reihenfolge

| Wann | Was du siehst | Ursache | Gegenmittel |
|---|---|---|---|
| `build` | OOM, oder Image 1 GB, oder macOS-venv im Linux-Image | 987 MB Kontext | beide `.dockerignore` |
| `build` | `No matching distribution for psycopg[binary]` | kein cp314-Rad | `python:3.13-slim` |
| erster Start | `api` in Neustartschleife, `host "db" not found` | `migrate` läuft, bevor Postgres hört | Healthcheck + `service_healthy` |
| erster Start | `ImproperlyConfigured: … fehlt` | **so gewollt** | `.env` ausfüllen — dieser laute Startfehler ist die Vermeidung des 403 |
| erster Start | `could not get certificate … timeout` | DNS falsch oder Port 80 zu | `dig`, `ufw`. **Nicht** in einer Schleife neu starten |
| `/admin/` | Seite **ohne jedes CSS** | `collectstatic` nicht gelaufen oder `/static/*` fehlt in Caddy | `STATIC_ROOT`, Einstiegspunkt, `static`-Volume in **beiden** Containern |
| **erstes Speichern** | `403 "CSRF check Failed"` | `is_secure()` falsch → `http://` ≠ `https://` | `SECURE_PROXY_SSL_HEADER` **und** `CSRF_TRUSTED_ORIGINS`, dazu `--forwarded-allow-ips '*'` |
| erstes Speichern, Variante | derselbe 403 | jemand hat `CSRF_COOKIE_HTTPONLY = True` gesetzt | zurück auf `False` |
| **erstes Abspielen** | `200` mit `Content-Length: 0` | `handle_response` greift nicht, Caddy reicht die leere 200 durch | `MODULSTACK_USE_X_ACCEL=0` als Rückfall |
| Abspielen am **iPhone** | schwarzer Player, Spulen tot | Django kann keine Ranges | die Bytes **müssen** von Caddy kommen; Probe muss 206 sein |
| Aufnahme > 2 min | „Fehler beim Hochladen", RAM-Spitze, OOM | `media.py:110` liest alles in den Speicher | der Einzeiler aus Abschnitt 3 |
| erster Export | `WORKER TIMEOUT` nach 30 s | `sync`-Worker hängt an der Dauer einer Anfrage | `gthread` |
| erster `/admin`-Blick | `ZoneInfoNotFoundError` **mittendrin** | kein `tzdata` im Image | `apt-get install tzdata` |
| nach dem Neuausrollen | „Expected a JavaScript module … text/html" | `try_files` über `/_app/*` gibt veralteten Chunks die Hülle | eigener `handle /_app/*` **ohne** `try_files` |
| Erkennung starten | `CompileError` / „magic word expected" | `.wasm` ohne `application/wasm` | der `@wasm`-Header |
| irgendwann | fremde Zugriffe auf Postgres | `ports:` am `db`-Dienst geht an der ufw **vorbei** | kein `ports:`, `core/data`-Netz `internal: true` |
| `down -v` | Zertifikat neu, Ratenlimit, Datenbank leer | `-v` löscht `caddy_data` mit | `down` **ohne** `-v` |

---

## 10. Bewusst weggelassen

- **whitenoise** — Caddy liefert `STATIC_ROOT` direkt.
- **CSP und `Permissions-Policy`** — eine Policy, die Kamera und Mikrofon einschränkt, nimmt der
  App ihren Zweck. Eine CSP müsste `wasm-unsafe-eval` **und** `connect-src huggingface.co`
  erlauben (das Whisper-Modell kommt zur Laufzeit von dort) und schützte dann vor fast nichts.
  Später, bewusst, erst mit Report-Only.
- **HSTS im ersten Durchgang** — zu leicht gesetzt, kaum zurückzunehmen. Nach zwei Wochen,
  `preload` nie.
- **Redis, Celery, Worker** — es gibt keine Hintergrundarbeit.
- **Getrennte Einstellungsmodule** — ein Schalter plus ein lauter Startfehler ist weniger Fläche
  als drei Dateien mit Importketten.
- **pgbouncer** — 2 Worker × 8 Threads = 16 Verbindungen bei 100 erlaubten.
- **Sentry, Prometheus, watchtower, CI/CD** — bei einem Benutzer ist `docker compose logs` das
  Werkzeug und `git pull && docker compose up -d --build` das Deployment.
- **`de_DE.UTF-8` als Sortierung** — nur falls „Ä hinter Z" störte.

---

## 11. Danach

Der Server ist der Riegel, nicht das Ziel. Sobald er steht:

| Etappe | Aufwand |
|---|---|
| Video als eigener Modus (Hochformat, `facingMode`, Takes, Download, Vollbild, Wake Lock) | 3–4,5 Tage |
| Handy: `viewport-fit`, Safe Area, Touch-Knopfgrössen, Teleprompter im Hochformat | 2–3,5 Tage |
| CRM-Backend (App `crm`, Modelle, `offset` und Suche in `db_api`) | 2–3,5 Tage |
| CRM-Oberfläche inkl. mobiler Lead-Liste mit `tel:`-Knopf | 3–5 Tage |

**Video ist der billigere Teil, obwohl es grösser aussieht.** `mediaRecorder.svelte.ts` (474 Z.)
kann Video vollständig, `Recording` hat `kind` audio|video, `audio_recordings` und
`video_recordings` sind zwei Namen auf ein Modell, Upload mit 200-MB-Grenze und besitzgeprüfte
Auslieferung stehen, `RecordingsList.svelte` spielt Video ab. Es fehlt kein Fundament — es fehlt
eine eigene Route, Hochformat und die Produktions-Ergonomie. Heute ist Video die dritte Stufe
eines Reglers „Mitschnitt" auf einer Seite namens **„Audio-Üben"**, und der Regler vergisst seine
Stellung bei jedem Neuladen.

Vor der neuen Seite zwei Extraktionen aus `modules/scripts/frontend/pages/AudioPracticePage.svelte` (1252 Zeilen), und die
Seite im gleichen Zug umstellen — sonst gibt es drei Varianten statt zwei:
`utils/scriptRun.svelte.ts` (Laden, Tokenisierung, Baumpfad) und
`components/Teleprompter.svelte` (Wortdarstellung, Autoscroll). Die Videoseite braucht davon
Laden, Tokens, Baumpfad, Autoscroll und Speichern — **nicht** Prüfungsmodus, `scoreSection`,
`DeliveryReport`, Engine-Wahl, Cue-Levels. Gut die Hälfte.

### Fallen für die Video-Etappe, damit sie nicht vergessen werden

1. **iOS schreibt das `moov`-Atom erst beim letzten Chunk.** Ein Anruf, ein App-Wechsel oder die
   Displaysperre mitten in der Aufnahme ergibt eine **unspielbare Datei**. Gegenmittel: ein Blob
   am Ende statt `timeslice`, Pause/Resume auf iOS meiden, nach `stop()` sofort hochladen, vor
   dem Upload per `loadedmetadata` prüfen, dass die Datei eine Dauer hat.
2. **Deshalb Takes je Abschnitt**, nie eine Datei über das ganze Skript. Safari beendet
   `getUserMedia` beim Sperren. Was ohnehin gewünscht ist (mehrere Versuche, bester behalten),
   ist hier die Risikominderung.
3. **Wake Lock** gibt es in Safari erst ab iOS 16.4, nur sichtbar, nur HTTPS, und muss bei
   `visibilitychange` neu angefordert werden. Anfordern, Fehler schlucken, nicht darauf bauen.
4. **Hochformat wird oft ignoriert.** `aspectRatio: 9/16` liefert bei vielen Kameras weiter
   1280×720. Verlässlich ist `width: {ideal: 1080}, height: {ideal: 1920}` plus das Anzeigen von
   `track.getSettings()` statt eines Versprechens. Und `aspect-video`
   (`audio-practice:1151`) muss weg, sonst zeigt die Vorschau einen Streifen.
5. **Whisper nicht auf die Videoseite importieren.** Die 26-MB-WASM-Datei hängt hinter einem
   `await import()` in `whisperRecognition.svelte.ts:105`, wird also erst beim Einschalten
   geholt — aber die Videoseite braucht keine Erkennung und sollte den Import gar nicht haben.
6. **200-MB-Deckel:** h264 im Hochformat sind 10–20 MB/min. Höchstdauer vorher anzeigen, bei
   80 % warnen.
7. **Die Sicherung packt alle Dateien eines Nutzers in eine Antwort** (`core/backend/platform/backup.py`). Mit
   30 Videos sind das Gigabytes im Request-Zyklus.
8. **`appCss.test.ts:109` verbietet `@media` auf oberster Ebene in `app.css`.**
   Breitenabhängiges gehört in `@utility` oder `@layer` mit verschachteltem `@media`.
