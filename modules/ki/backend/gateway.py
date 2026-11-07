"""
Mit einem OpenAI-kompatiblen Dienst sprechen (`/models`, `/chat/completions` mit `stream`).

Ueber den ausgehenden Client des Core (`core/backend/outbound/`), nicht ueber das Paket `openai`:
so gelten Zeitlimits, die Zertifikate des Systems, das Protokoll der Aufrufe (ohne Inhalt und
Schluessel) und im Test das nachgebaute Netz - wie bei jeder anderen Verbindung. Das Format der
Antwort ist schlicht: Zeilen `data: {json}` mit `choices[0].delta.content`, am Ende `data: [DONE]`.

Fehler werden zu `GatewayError` mit einem Satz fuer Menschen - nie mit Adresse, Schluessel oder
dem Text, den der Dienst zurueckschickt (der landet im Log).
"""

import hashlib
import json
import logging

import httpx
from django.core.cache import cache

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request, stream

from . import limits
from .providers import Access

log = logging.getLogger(__name__)

PURPOSE = "ki"
#: Bis das erste Wort kommt, darf ein grosses Modell eine Weile rechnen.
STREAM_TIMEOUT = httpx.Timeout(120.0, connect=5.0)
#: Die Liste der Modelle aendert sich selten - eine Minute zwischenspeichern.
MODELS_TTL = 60


class GatewayError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _headers(access: Access) -> dict:
    headers = {"Accept": "application/json"}
    if access.api_key:
        headers["Authorization"] = f"Bearer {access.api_key}"
    return headers


def _status_error(status: int) -> GatewayError:
    if status in (401, 403):
        return GatewayError(tr("Der KI-Dienst lehnt den Schlüssel ab."))
    if status == 404:
        return GatewayError(tr("Dieses Modell kennt der KI-Dienst nicht."))
    if status == 429:
        return GatewayError(tr("Der KI-Dienst ist gerade ausgelastet - bitte gleich noch einmal."), 429)
    return GatewayError(tr("Der KI-Dienst antwortet mit {status}.", status=status))


def _cache_key(access: Access) -> str:
    raw = f"{access.source}|{access.base_url}|{hashlib.sha256(access.api_key.encode()).hexdigest()}"
    return "ki:models:" + hashlib.sha256(raw.encode()).hexdigest()


def list_models(access: Access, *, fresh: bool = False) -> list[str]:
    """Die Modelle des Dienstes (`GET /models`), sortiert - kurz zwischengespeichert."""
    key = _cache_key(access)
    if not fresh:
        cached = cache.get(key)
        if cached is not None:
            return cached
    try:
        response = request("GET", f"{access.base_url}/models", headers=_headers(access), purpose=PURPOSE,
                           timeout=15, raise_for_status=False)
    except OutboundError as error:
        log.warning("KI: Modelle nicht abrufbar: %s", error)
        raise GatewayError(tr("Der KI-Dienst ist nicht erreichbar.")) from error
    if response.status_code >= 400:
        raise _status_error(response.status_code)
    try:
        data = response.json()
    except ValueError as error:
        raise GatewayError(tr("Der KI-Dienst hat keine lesbare Antwort geschickt.")) from error
    entries = data.get("data") if isinstance(data, dict) else None
    models = sorted({str(e.get("id")) for e in entries or [] if isinstance(e, dict) and e.get("id")})
    cache.set(key, models, MODELS_TTL)
    return models


#: So viele Werkzeugaufrufe nimmt eine Runde an, so lang duerfen ihre Argumente sein (KI 0.4).
MAX_TOOL_CALLS = 8
MAX_ARGUMENTS = 20_000


def _collect_tool_calls(found: dict, deltas) -> None:
    """Werkzeugaufrufe kommen in Stuecken (`delta.tool_calls[i]`), je `index` zusammengesetzt."""
    for item in deltas if isinstance(deltas, list) else []:
        if not isinstance(item, dict):
            continue
        index = item.get("index") if isinstance(item.get("index"), int) else len(found)
        if index not in found and len(found) >= MAX_TOOL_CALLS:
            continue
        call = found.setdefault(index, {"id": "", "name": "", "arguments": ""})
        if isinstance(item.get("id"), str) and item["id"]:
            call["id"] = item["id"][:100]
        function = item.get("function") if isinstance(item.get("function"), dict) else {}
        if isinstance(function.get("name"), str):
            call["name"] = (call["name"] + function["name"])[:128]
        if isinstance(function.get("arguments"), str) and len(call["arguments"]) < MAX_ARGUMENTS:
            call["arguments"] = (call["arguments"] + function["arguments"])[:MAX_ARGUMENTS]


def too_slow() -> GatewayError:
    return GatewayError(tr("Die Antwort hat zu lange gedauert und ist hier abgeschnitten."))


#: Mehr Token je Antwort zaehlt niemand - ein Dienst, der Unsinn meldet, sprengt sonst die Spalte.
MAX_TOKENS = 100_000_000


def _tokens(usage) -> int | None:
    """Die Token aus `usage` (OpenAI: `total_tokens`, sonst Frage + Antwort) - `None`, wenn nichts Lesbares."""
    if not isinstance(usage, dict):
        return None
    total = usage.get("total_tokens")
    if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
        return min(total, MAX_TOKENS)
    parts = [usage.get("prompt_tokens"), usage.get("completion_tokens")]
    numbers = [p for p in parts if isinstance(p, int) and not isinstance(p, bool) and p >= 0]
    return min(sum(numbers), MAX_TOKENS) if numbers else None


def _deltas(lines, tool_calls: dict | None = None, meta: dict | None = None, deadline: float | None = None):
    """
    Aus den Zeilen der Antwort die Textstuecke - bis `[DONE]`. Werkzeugaufrufe (KI 0.4) sammelt
    `tool_calls` (`{index: {id, name, arguments}}`), wenn es mitkommt; die Token (KI 1.0) `meta["tokens"]`.
    Nach `deadline` (`limits.now()`) ist Schluss - auch wenn der Dienst nur Zeilen ohne Text schickt.
    """
    for line in lines:
        if limits.past(deadline):
            raise too_slow()
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            return
        try:
            event = json.loads(payload)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("error"):
            log.warning("KI: Fehler im Strom: %s", str(event.get("error"))[:300])
            raise GatewayError(tr("Der KI-Dienst hat die Antwort abgebrochen."))
        if meta is not None and isinstance(event, dict) and _tokens(event.get("usage")) is not None:
            meta["tokens"] = _tokens(event.get("usage"))
        for choice in event.get("choices") or [] if isinstance(event, dict) else []:
            delta = (choice or {}).get("delta") or {} if isinstance(choice, dict) else {}
            text = delta.get("content") if isinstance(delta, dict) else None
            if isinstance(text, str) and text:
                yield text
            if tool_calls is not None and isinstance(delta, dict) and delta.get("tool_calls"):
                _collect_tool_calls(tool_calls, delta["tool_calls"])


def _lines(chunks):
    """Bytes, wie sie kommen, in Zeilen - ein Stueck endet nicht an einer Zeile."""
    buffer = b""
    for chunk in chunks:
        buffer += chunk
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            yield line.decode("utf-8", errors="replace")
    if buffer:
        yield buffer.decode("utf-8", errors="replace")


def stream_chat(access: Access, model: str, messages: list[dict], tools: list[dict] | None = None, *,
                deadline: float | None = None):
    """
    Die Antwort Stueck fuer Stueck (Text). Wirft `GatewayError`, bevor das erste Stueck kommt,
    wenn der Dienst nicht will; bricht der Aufrufer ab (`close()`), schliesst die Verbindung.

    `tools` (KI 0.4): Werkzeuge im Format von OpenAI (`{"type": "function", "function": {…}}`).
    Ruft das Modell welche auf, stehen sie nach dem letzten Stueck in `Pieces.tool_calls`.
    Ohne `tools` geht nichts davon an den Dienst.

    `deadline` (KI 1.0): bis dahin (`limits.now()`) laeuft die Antwort, dann `GatewayError`.
    Die Token meldet der Dienst am Ende (`stream_options.include_usage`) - in `Pieces.tokens`.
    """
    try:
        response, chunks = stream(
            "POST", f"{access.base_url}/chat/completions", purpose=PURPOSE, timeout=STREAM_TIMEOUT,
            # Ohne Stueckgroesse reicht httpx weiter, was ankommt - sonst sammelte es bis 1 MB.
            chunk_size=None,
            headers={**_headers(access), "Accept": "text/event-stream"},
            json={"model": model, "messages": messages, "stream": True,
                  # Am Ende die Token (OpenAI, vLLM, LiteLLM, Ollama) - fuer den Verbrauch je Konto.
                  "stream_options": {"include_usage": True},
                  **({"tools": tools} if tools else {}),
                  # OpenAI `user`: wer fragt - ein Gateway mit Stufen je Benutzer zaehlt danach.
                  **({"user": access.user} if access.user else {})},
        )
    except OutboundError as error:
        log.warning("KI: Dienst nicht erreichbar: %s", error)
        raise GatewayError(tr("Der KI-Dienst ist nicht erreichbar.")) from error
    if response.status_code >= 400:
        try:
            body = next(iter(chunks), b"")
            log.warning("KI: %s antwortet %s: %s", PURPOSE, response.status_code, body[:300])
        finally:
            chunks.close()
        raise _status_error(response.status_code)

    found: dict = {}
    meta: dict = {}

    def pieces():
        try:
            yield from _deltas(_lines(chunks), found if tools else None, meta, deadline)
        except httpx.HTTPError as error:
            log.warning("KI: Strom abgerissen: %s", error.__class__.__name__)
            raise GatewayError(tr("Die Verbindung zum KI-Dienst ist abgerissen.")) from error
        finally:
            chunks.close()

    return Pieces(pieces(), chunks, found, meta)


class Pieces:
    """
    Die Textstuecke aus `stream_chat`. `close()` schliesst die Verbindung zum Dienst auch, wenn
    nie gelesen wurde - ein Generator liefe sein `finally` dann nicht.
    """

    def __init__(self, pieces, chunks, tool_calls: dict | None = None, meta: dict | None = None):
        self._pieces, self._chunks = pieces, chunks
        self._tool_calls = tool_calls if tool_calls is not None else {}
        self._meta = meta if meta is not None else {}

    @property
    def tokens(self) -> int | None:
        """Die Token der Antwort, wenn der Dienst sie gemeldet hat (am Ende des Stroms)."""
        return self._meta.get("tokens")

    @property
    def tool_calls(self) -> list[dict]:
        """Die Werkzeugaufrufe der Runde (`[{id, name, arguments}]`) - erst nach dem letzten Stueck vollstaendig."""
        return [call for _index, call in sorted(self._tool_calls.items()) if call["name"]]

    def __iter__(self):
        return self

    def __next__(self) -> str:
        return next(self._pieces)

    def close(self) -> None:
        try:
            self._pieces.close()
        finally:
            self._chunks.close()
