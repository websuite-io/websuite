"""
Das Format „UI Message Stream“ des AI SDK (Protokoll `v1`), wie es `@ai-sdk/svelte` liest.

Server-Sent Events, je Teil eine Zeile `data: {json}` und eine Leerzeile; am Ende `data: [DONE]`.
Beschrieben in `node_modules/ai/docs/04-ai-sdk-ui/50-stream-protocol.mdx`. Der Kopf
`x-vercel-ai-ui-message-stream: v1` sagt dem Browser, dass es dieses Format ist.
"""

import json

HEADER = "x-vercel-ai-ui-message-stream"
VERSION = "v1"


def event(part: dict) -> bytes:
    return f"data: {json.dumps(part, ensure_ascii=False, separators=(',', ':'))}\n\n".encode()


def start(message_id: str | None, metadata: dict | None = None) -> bytes:
    """`message_id=None`: die Antwort geht in der letzten Nachricht weiter (nach einer Bestaetigung, KI 0.4)."""
    part = {"type": "start"}
    if message_id:
        part["messageId"] = message_id
    if metadata:
        part["messageMetadata"] = metadata
    return event(part)


def text_start(part_id: str) -> bytes:
    return event({"type": "text-start", "id": part_id})


def text_delta(part_id: str, delta: str) -> bytes:
    return event({"type": "text-delta", "id": part_id, "delta": delta})


def text_end(part_id: str) -> bytes:
    return event({"type": "text-end", "id": part_id})


def data(name: str, part_id: str, value: dict) -> bytes:
    """Ein eigener Teil `data-<name>`; mit derselben `id` ersetzt er den vorigen (Werkzeugaufrufe, KI 0.4)."""
    return event({"type": f"data-{name}", "id": part_id, "data": value})


def error(text: str) -> bytes:
    return event({"type": "error", "errorText": text})


def finish(metadata: dict | None = None) -> bytes:
    part = {"type": "finish"}
    if metadata:
        part["messageMetadata"] = metadata
    return event(part)


def done() -> bytes:
    return b"data: [DONE]\n\n"
