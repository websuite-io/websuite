"""
Wazuh lesen - Alarme, Agent dieses Servers, Dateiintegritaet. Nur lesend, nur Administratoren.

Zwei Verbindungen des Core (Einstellungen → Verbindungen), beide mit TLS-Pruefung:

- **Wazuh-API** (Art `wazuh`, Manager, meist Port 55000): Anmeldung mit Benutzer und Passwort an
  `POST /security/user/authenticate` (gibt ein JWT fuer 15 Minuten) oder ein fertiges Token. Daraus
  der Agent (`GET /agents?name=…`) und die Dateiintegritaet (`GET /syscheck/{agent}` nach Datum,
  `GET /syscheck/{agent}/last_scan`).
- **Wazuh-Indexer** (Art `wazuh_indexer`, OpenSearch, meist Port 9200): die **Alarme**. Die
  Wazuh-API 4.x hat keinen Endpunkt fuer Alarme - sie liegen nur im Indexer (`wazuh-alerts-*`).
  Ohne Indexer gibt es Agent und Dateiintegritaet, aber keine Alarme.

Beide: nur `https://` (Core), Zertifikat gegen die Zertifikate des Systems geprueft - oder gegen ein
eigenes CA-Zertifikat (Option `ca`, PEM; dann **nur** gegen diese CA). Heisst das Zertifikat anders als
die Adresse (etwa `wazuh.indexer` aus dem Docker-Compose von Wazuh), sagt `tls_name`, welcher Name
geprueft wird. Empfohlen: eigener Wazuh-Benutzer mit nur lesender Rolle (README).

Einstellung in `DATA_DIR/libreworkspace-wazuh.json`: welche Verbindungen, Name des Agenten, ab welcher
Stufe Alarme gezeigt und ab welcher sie gemeldet werden (Ereignis und Glocke).
"""

from __future__ import annotations

import json
import os
import re
import ssl
from datetime import datetime, timedelta, timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request as outbound
from core.backend.platform import connections, events, notifications

MODULE = "libreworkspace.wazuh"
KIND_API, KIND_INDEXER = "wazuh", "wazuh_indexer"
EVENT = "libreworkspace.wazuh.alarm"
FILE, STATE = "libreworkspace-wazuh.json", "libreworkspace-wazuh-state.json"
DEFAULTS = {"api": "", "indexer": "", "agent": "", "min_level": 7, "notify_level": 12}
AGENT = re.compile(r"^[A-Za-z0-9._-]{0,128}$")
HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
_PEM = re.compile(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", re.S)
MAX_CA = 20_000
#: So viele Alarme und Dateien zeigt die Seite.
SHOWN = 50
#: Minuten zwischen zwei Blicken der Aufgabe.
EVERY = 5
TIMEOUT = 15


class WazuhError(Exception):
    """Ein Satz fuer die Oberflaeche - ohne Adresse, Zugangsdaten oder Ausnahme darin."""


# --------------------------------------------------------------------------- #
# Einstellung
# --------------------------------------------------------------------------- #


def _path(name: str) -> Path:
    return Path(settings.DATA_DIR) / name


def _read(name: str) -> dict:
    try:
        data = json.loads(_path(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(name: str, data: dict) -> None:
    path = _path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _level(value, default: int, high: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= high else default


def read_settings() -> dict:
    data = _read(FILE)
    agent = str(data.get("agent") or "")
    return {
        "api": str(data.get("api") or "")[:64],
        "indexer": str(data.get("indexer") or "")[:64],
        "agent": agent if AGENT.match(agent) else "",
        "min_level": _level(data.get("min_level"), DEFAULTS["min_level"], 15),
        "notify_level": _level(data.get("notify_level"), DEFAULTS["notify_level"], 16),
    }


def clean_settings(body: dict) -> dict:
    """Pruefen, was die Oberflaeche schickt - `ValueError` mit einem Satz."""
    current = read_settings()
    values = dict(current)
    for name, kind in (("api", KIND_API), ("indexer", KIND_INDEXER)):
        if name in body:
            value = str(body.get(name) or "")
            if value and connections.get(value, kind) is None:
                raise ValueError(tr("Diese Verbindung gibt es nicht."))
            values[name] = value
    if "agent" in body:
        agent = str(body.get("agent") or "").strip()
        if not AGENT.match(agent):
            raise ValueError(tr("Der Name des Agenten: Buchstaben, Ziffern, Punkt, Strich."))
        values["agent"] = agent
    for name, high in (("min_level", 15), ("notify_level", 16)):
        if name in body:
            value = body.get(name)
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= high:
                raise ValueError(tr("Stufen gehen von 0 bis {high}.", high=high))
            values[name] = value
    return values


def write_settings(values: dict) -> dict:
    _write(FILE, {k: values[k] for k in DEFAULTS})
    cache.delete("libreworkspace-wazuh-overview")
    return read_settings()


def configured() -> bool:
    current = read_settings()
    return bool(current["api"] or current["indexer"])


def interval() -> int:
    """Die Aufgabe laeuft nur mit Indexer (die Alarme) und einer Schwelle unter 16."""
    current = read_settings()
    return EVERY if current["indexer"] and current["notify_level"] <= 15 else 0


# --------------------------------------------------------------------------- #
# Verbindungen: Felder, Pruefen, TLS
# --------------------------------------------------------------------------- #


def connection_fields(prefix: str) -> tuple:
    return (
        {"name": "url", "label": f"{prefix}.url", "type": "url"},
        {"name": "auth", "label": "libreworkspace.wazuh.connection.auth", "type": "select",
         "choices": [{"value": "password", "label": "libreworkspace.wazuh.connection.auth.password"},
                     {"value": "token", "label": "libreworkspace.wazuh.connection.auth.token"}]},
        {"name": "username", "label": "libreworkspace.wazuh.connection.username", "type": "text",
         "when": {"auth": ["password"]}, "hint": f"{prefix}.usernameHint"},
        {"name": "secret", "label": "libreworkspace.wazuh.connection.secret", "type": "secret"},
        {"name": "ca", "label": "libreworkspace.wazuh.connection.ca", "type": "text",
         "hint": "libreworkspace.wazuh.connection.caHint"},
        {"name": "tls_name", "label": "libreworkspace.wazuh.connection.tlsName", "type": "text",
         "hint": "libreworkspace.wazuh.connection.tlsNameHint"},
    )


def normalize_ca(text: str) -> str:
    """PEM aus einem einzeiligen Feld (Zeilenumbrueche fehlen dann) wieder in Form bringen."""
    text = (text or "").strip()
    if not text:
        return ""
    if len(text) > MAX_CA:
        raise ValueError(tr("Das CA-Zertifikat ist zu lang."))
    blocks = []
    for body in _PEM.findall(text):
        data = re.sub(r"\s+", "", body)
        if not data or not re.fullmatch(r"[A-Za-z0-9+/=]+", data):
            raise ValueError(tr("Das CA-Zertifikat ist kein PEM (-----BEGIN CERTIFICATE-----)."))
        lines = [data[i:i + 64] for i in range(0, len(data), 64)]
        blocks.append("-----BEGIN CERTIFICATE-----\n" + "\n".join(lines) + "\n-----END CERTIFICATE-----\n")
    if not blocks:
        raise ValueError(tr("Das CA-Zertifikat ist kein PEM (-----BEGIN CERTIFICATE-----)."))
    pem = "".join(blocks)
    try:
        ssl.create_default_context(cadata=pem)
    except (ssl.SSLError, ValueError) as exc:
        raise ValueError(tr("Das CA-Zertifikat lässt sich nicht lesen.")) from exc
    return pem


def clean(connection) -> None:
    """`clean` der Verbindungsarten: Anmeldung vollstaendig, CA als PEM, Name im Zertifikat."""
    options = connection.options or {}
    auth = options.get("auth") or "password"
    if auth == "password" and not str(options.get("username") or "").strip():
        raise ValueError(tr("Bei Benutzer und Passwort fehlt der Benutzer."))
    options["ca"] = normalize_ca(str(options.get("ca") or ""))
    name = str(options.get("tls_name") or "").strip()
    if name and not HOST.match(name):
        raise ValueError(tr("Der Name im Zertifikat: etwa wazuh.indexer oder log.example.org."))
    options["tls_name"] = name
    options["username"] = str(options.get("username") or "").strip()[:128]
    connection.options = options


def _tls(connection) -> dict:
    """`verify` (System oder nur die eigene CA) und, wenn gesetzt, der Name, der geprueft wird."""
    options = connection.options or {}
    kwargs: dict = {}
    ca = str(options.get("ca") or "")
    if ca:
        try:
            kwargs["verify"] = ssl.create_default_context(cadata=ca)
        except (ssl.SSLError, ValueError) as exc:
            raise WazuhError(tr("Das CA-Zertifikat der Verbindung lässt sich nicht lesen.")) from exc
    name = str(options.get("tls_name") or "")
    if name and HOST.match(name):
        kwargs["extensions"] = {"sni_hostname": name}
    return kwargs


def _fail(exc: OutboundError, what: str) -> WazuhError:
    if exc.status in (401, 403):
        return WazuhError(tr("{what} lehnt die Anmeldung ab.", what=what))
    if exc.status is not None:
        return WazuhError(tr("{what} antwortet mit {status}.", what=what, status=exc.status))
    text = str(exc)
    if "Zertifikat" in text or "certificate" in text.lower():
        return WazuhError(tr("{what}: das Zertifikat passt nicht (CA oder Name im Zertifikat prüfen).", what=what))
    return WazuhError(tr("{what} ist nicht erreichbar.", what=what))


def _json(response) -> dict:
    try:
        data = response.json()
    except ValueError as exc:
        raise WazuhError(tr("Wazuh hat keine lesbare Antwort geschickt.")) from exc
    if not isinstance(data, dict):
        raise WazuhError(tr("Wazuh hat keine lesbare Antwort geschickt."))
    return data


def _token(connection, *, fresh: bool = False) -> str:
    options = connection.options or {}
    if options.get("auth") == "token":
        return connection.secret
    key = f"libreworkspace-wazuh-token:{connection.pk}:{connection.updated_at.timestamp() if connection.updated_at else 0}"
    if not fresh and (token := cache.get(key)):
        return token
    try:
        response = outbound("POST", f"{connection.url}/security/user/authenticate", purpose=MODULE, timeout=TIMEOUT,
                            auth=(str(options.get("username") or ""), connection.secret), retry=False, **_tls(connection))
    except OutboundError as exc:
        raise _fail(exc, tr("Die Wazuh-API")) from exc
    token = (_json(response).get("data") or {}).get("token")
    if not isinstance(token, str) or not token:
        raise WazuhError(tr("Die Wazuh-API hat kein Token geschickt."))
    cache.set(key, token, 600)  # Wazuh gibt 900 Sekunden
    return token


def api_get(connection, path: str, params: dict | None = None) -> dict:
    """GET bei der Wazuh-API, mit Token; ein abgelaufenes Token wird einmal erneuert."""
    for attempt in (0, 1):
        token = _token(connection, fresh=attempt == 1)
        try:
            response = outbound("GET", f"{connection.url}{path}", purpose=MODULE, timeout=TIMEOUT, params=params or {},
                                headers={"Authorization": f"Bearer {token}"}, **_tls(connection))
        except OutboundError as exc:
            if exc.status == 401 and attempt == 0 and (connection.options or {}).get("auth") != "token":
                continue
            raise _fail(exc, tr("Die Wazuh-API")) from exc
        return _json(response)
    raise WazuhError(tr("Die Wazuh-API lehnt die Anmeldung ab."))


def _indexer_auth(connection) -> dict:
    options = connection.options or {}
    if options.get("auth") == "token":
        return {"headers": {"Authorization": f"Bearer {connection.secret}"}}
    return {"auth": (str(options.get("username") or ""), connection.secret)}


def indexer_search(connection, body: dict) -> dict:
    """Suche in `wazuh-alerts-*` - eine Suche liest nur (POST ist hier die Form der Abfrage)."""
    try:
        response = outbound("POST", f"{connection.url}/wazuh-alerts-*/_search", purpose=MODULE, timeout=TIMEOUT,
                            json=body, retry=True, **_indexer_auth(connection), **_tls(connection))
    except OutboundError as exc:
        raise _fail(exc, tr("Der Wazuh-Indexer")) from exc
    return _json(response)


def test_api(connection) -> dict:
    try:
        data = api_get(connection, "/")
    except WazuhError as exc:
        return {"ok": False, "detail": str(exc)}
    version = str((data.get("data") or {}).get("api_version") or "")[:40]
    return {"ok": True, "detail": tr("Wazuh-API {version} erreichbar.", version=version).strip(), "extra": {"version": version}}


def test_indexer(connection) -> dict:
    try:
        data = indexer_search(connection, {"size": 0, "query": {"match_all": {}}})
    except WazuhError as exc:
        return {"ok": False, "detail": str(exc)}
    total = (data.get("hits") or {}).get("total")
    count = total.get("value") if isinstance(total, dict) else total
    return {"ok": True, "detail": tr("Wazuh-Indexer erreichbar, {count} Alarme.", count=count if isinstance(count, int) else 0)}


def in_use(connection) -> list[str]:
    current = read_settings()
    return ["libreworkspace.wazuh.connection.usedBy"] if str(connection.id) in (current["api"], current["indexer"]) else []


# --------------------------------------------------------------------------- #
# Lesen
# --------------------------------------------------------------------------- #


def _text(value, limit: int = 300) -> str:
    return str(value)[:limit] if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def _items(data: dict) -> list[dict]:
    items = ((data.get("data") or {}).get("affected_items")) if isinstance(data.get("data"), dict) else None
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def agent(connection, name: str) -> dict | None:
    """Der Agent dieses Servers - ohne Namen der erste ausser dem Manager (000)."""
    params = {"select": "id,name,status,version,lastKeepAlive,os.name,os.version,ip", "limit": 5}
    if name:
        params["name"] = name
    rows = [r for r in _items(api_get(connection, "/agents", params)) if name or r.get("id") != "000"]
    if not rows:
        return None
    row = rows[0]
    os_info = row.get("os") if isinstance(row.get("os"), dict) else {}
    return {
        "id": _text(row.get("id"), 10),
        "name": _text(row.get("name"), 128),
        "status": _text(row.get("status"), 30),
        "version": _text(row.get("version"), 40),
        "last_keep_alive": _text(row.get("lastKeepAlive"), 40),
        "os": " ".join(x for x in (_text(os_info.get("name"), 60), _text(os_info.get("version"), 40)) if x),
        "ip": _text(row.get("ip"), 64),
    }


AGENT_ID = re.compile(r"^\d{3,6}$")


def fim(connection, agent_id: str) -> dict:
    """Letzter Durchlauf der Dateiintegritaet und die zuletzt geaenderten Dateien."""
    if not AGENT_ID.match(agent_id or ""):
        return {"last_scan": None, "files": []}
    scans = _items(api_get(connection, f"/syscheck/{agent_id}/last_scan"))
    scan = scans[0] if scans else {}
    files = _items(api_get(connection, f"/syscheck/{agent_id}", {"sort": "-date", "limit": 20,
                                                                  "select": "file,date,changes,type,size,uname"}))
    return {
        "last_scan": {"start": _text(scan.get("start"), 40), "end": _text(scan.get("end"), 40)} if scan else None,
        "files": [{"file": _text(f.get("file"), 500), "date": _text(f.get("date"), 40), "changes": f.get("changes")
                   if isinstance(f.get("changes"), int) else None, "type": _text(f.get("type"), 20),
                   "user": _text(f.get("uname"), 64)} for f in files[:20]],
    }


def _alert(hit: dict) -> dict | None:
    source = hit.get("_source") if isinstance(hit.get("_source"), dict) else None
    if source is None:
        return None
    rule = source.get("rule") if isinstance(source.get("rule"), dict) else {}
    agent_info = source.get("agent") if isinstance(source.get("agent"), dict) else {}
    syscheck = source.get("syscheck") if isinstance(source.get("syscheck"), dict) else {}
    level = rule.get("level")
    groups = rule.get("groups") if isinstance(rule.get("groups"), list) else []
    return {
        "id": _text(hit.get("_id"), 100),
        "time": _text(source.get("timestamp"), 40),
        "level": level if isinstance(level, int) and not isinstance(level, bool) else 0,
        "rule": _text(rule.get("id"), 20),
        "description": _text(rule.get("description"), 300),
        "groups": [_text(g, 40) for g in groups[:6] if isinstance(g, str)],
        "agent": _text(agent_info.get("name"), 128),
        "path": _text(syscheck.get("path"), 500),
        "event": _text(syscheck.get("event"), 20),
    }


def _query(agent_name: str, min_level: int, since: str, *, fim_only: bool = False) -> dict:
    filters: list[dict] = [{"range": {"rule.level": {"gte": min_level}}}, {"range": {"timestamp": {"gte": since}}}]
    if agent_name:
        filters.append({"term": {"agent.name": agent_name}})
    if fim_only:
        filters.append({"term": {"rule.groups": "syscheck"}})
    return {"bool": {"filter": filters}}


def alerts(connection, agent_name: str, min_level: int, since: str = "now-24h", *, fim_only: bool = False,
           size: int = SHOWN) -> dict:
    data = indexer_search(connection, {
        "size": max(1, min(size, 200)),
        "sort": [{"timestamp": {"order": "desc"}}],
        "track_total_hits": True,
        "_source": ["timestamp", "rule.id", "rule.level", "rule.description", "rule.groups", "agent.name",
                    "syscheck.path", "syscheck.event"],
        "query": _query(agent_name, min_level, since, fim_only=fim_only),
    })
    hits = (data.get("hits") or {}) if isinstance(data.get("hits"), dict) else {}
    rows = [a for a in (_alert(h) for h in hits.get("hits") or [] if isinstance(h, dict)) if a]
    total = hits.get("total")
    count = total.get("value") if isinstance(total, dict) else total
    return {"total": count if isinstance(count, int) else len(rows), "alerts": rows}


def overview() -> dict:
    """Was die Seite Gesundheit zeigt - eine Minute zwischengespeichert; Fehler je Teil, nie ganz."""
    cached = cache.get("libreworkspace-wazuh-overview")
    if cached is not None:
        return cached
    current = read_settings()
    result: dict = {"configured": configured(), "settings": current, "agent": None, "agent_error": "",
                    "fim": None, "alerts": None, "alerts_error": "", "fim_events": None}
    api = connections.get(current["api"], KIND_API) if current["api"] else None
    indexer = connections.get(current["indexer"], KIND_INDEXER) if current["indexer"] else None
    if api is not None:
        try:
            result["agent"] = agent(api, current["agent"])
            if result["agent"]:
                result["fim"] = fim(api, result["agent"]["id"])
        except WazuhError as exc:
            result["agent_error"] = str(exc)
    if indexer is not None:
        try:
            result["alerts"] = alerts(indexer, current["agent"], current["min_level"])
            result["fim_events"] = alerts(indexer, current["agent"], 0, fim_only=True, size=20)
        except WazuhError as exc:
            result["alerts_error"] = str(exc)
    cache.set("libreworkspace-wazuh-overview", result, 60)
    return result


# --------------------------------------------------------------------------- #
# Melden: neue Alarme ab der Schwelle als Ereignis und in der Glocke
# --------------------------------------------------------------------------- #


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _parse(value: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def watch() -> str:
    current = read_settings()
    indexer = connections.get(current["indexer"], KIND_INDEXER) if current["indexer"] else None
    if indexer is None or current["notify_level"] > 15:
        return "Kein Indexer"
    state = _read(STATE)
    since = str(state.get("since") or "") or _iso(datetime.now(timezone.utc) - timedelta(minutes=10))
    seen = set(state.get("seen") or [])
    found = alerts(indexer, current["agent"], current["notify_level"], since, size=100)["alerts"]
    new = [a for a in found if a["id"] and a["id"] not in seen]
    if not new:
        return "Keine neuen Alarme"
    new.sort(key=lambda a: a["time"])
    for row in new[-20:]:
        events.notify(EVENT, {k: row[k] for k in ("id", "time", "level", "rule", "description", "groups", "agent", "path")})
    top = max(new, key=lambda a: (a["level"], a["time"]))
    for user in get_user_model().objects.filter(is_staff=True, is_active=True):
        notifications.notify(user, module=MODULE, key="libreworkspace.wazuh.notify",
                             params={"count": len(new), "level": top["level"], "rule": top["description"][:120]},
                             href="/libreworkspace/gesundheit", dedupe=f"wazuh-{new[-1]['id']}")
    # Weiter ab dem neuesten Zeitpunkt; was genau dann kam, ist gesehen (die Abfrage nimmt `gte`).
    newest = new[-1]["time"]
    moment = _parse(newest)
    _write(STATE, {"since": _iso(moment) if moment else since,
                   "seen": [a["id"] for a in found if a["time"] == newest][:200]})
    return f"{len(new)} neue Alarme"
