"""
Der Inhalt einer Lektion: Dokument des Blockeditors (`core/backend/platform/blockdoc.py`).

- `check_publishable(doc)`: veroeffentlicht wird nur mit Alt-Text an jedem Bild - wer nicht sieht, soll wissen, was
  darauf ist (`docs/frontend/blockeditor.md`).
"""

from __future__ import annotations

from ninja.errors import HttpError

from core.backend.i18n import tr


def check_publishable(doc) -> None:
    content = doc.get("content") if isinstance(doc, dict) else None
    for block in content or []:
        if not isinstance(block, dict) or block.get("type") != "image":
            continue
        attrs = block.get("attrs") if isinstance(block.get("attrs"), dict) else {}
        if not str(attrs.get("alt") or "").strip():
            raise HttpError(400, tr("Vor dem Veröffentlichen braucht jedes Bild einen Alt-Text."))
