"""
XML ohne Parser zerlegen - **linear**, auch wenn Endtags fehlen (Core 1.3.8).

Fuer Dateien, die jemand hochlaedt (xlsx im Import, `tabular.py`): kein XML-Parser heisst keine
Entitaeten und keine DTD, also nichts, was sich aufblaehen liesse. Ein Muster wie
`<row>(.*?)</row>` ist dafuer aber ungeeignet: fehlt das Endtag, sucht es von jedem Starttag bis
ans Ende der Datei - quadratisch, bei wenigen hundert KB schon Sekunden. Hier wird jedes Tag einmal
angefasst: ein Muster findet nur Start- und Endtags (`[^<>]*` endet am naechsten `<`), gepaart wird
in einem Durchlauf. Ein Element ohne Endtag endet am naechsten Starttag desselben Namens.

    for attrs, body in elements(sheet, b"row"):
        for cell_attrs, cell_body in elements(body, b"c"):
            ...
    attributes(b' r="A1" t="s"')   # {b"r": b"A1", b"t": b"s"}
    without(item, b"rPh")          # der Text ohne diese Elemente

Namensraeume (`x:row`) gelten wie ohne. Verschachtelt gleichnamige Elemente kennt es nicht - in
den Teilen einer xlsx (Zeile, Zelle, Text) gibt es die nicht.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterator

_ATTR = re.compile(rb'(?<![\w:.-])([\w.-]+(?::[\w.-]+)?)\s*=\s*"([^"]*)"')


@lru_cache(maxsize=64)
def _tags(name: bytes) -> re.Pattern:
    # Start- oder Endtag dieses Namens, mit oder ohne Praefix; `[^<>]*` bleibt im Tag.
    return re.compile(rb"<(/?)(?:[\w.-]+:)?" + re.escape(name) + rb"(?=[\s/>])([^<>]*)>")


def spans(data: bytes, name: bytes) -> Iterator[tuple[bytes, int, int, int, int]]:
    """`(attrs, body_start, body_end, outer_start, outer_end)` je Element - ein Durchlauf."""
    pending: tuple[bytes, int, int] | None = None  # attrs, Anfang des Elements, Anfang des Inhalts
    for match in _tags(name).finditer(data):
        closing, attrs = match.group(1), match.group(2)
        if closing:
            if pending is not None:
                yield pending[0], pending[2], match.start(), pending[1], match.end()
                pending = None
            continue
        if pending is not None:  # ohne Endtag - endet hier
            yield pending[0], pending[2], match.start(), pending[1], match.start()
            pending = None
        if attrs.rstrip().endswith(b"/"):
            yield attrs.rstrip()[:-1], match.end(), match.end(), match.start(), match.end()
        else:
            pending = (attrs, match.start(), match.end())
    if pending is not None:
        yield pending[0], pending[2], len(data), pending[1], len(data)


def elements(data: bytes, name: bytes) -> Iterator[tuple[bytes, bytes]]:
    """`(attrs, body)` je Element `name` - leer bei `<name/>`."""
    for attrs, start, end, _, _ in spans(data, name):
        yield attrs, data[start:end]


def first(data: bytes, name: bytes) -> bytes | None:
    """Der Inhalt des ersten Elements `name` - `None`, wenn es keines gibt."""
    for _, body in elements(data, name):
        return body
    return None


def without(data: bytes, name: bytes) -> bytes:
    """`data` ohne die Elemente `name` (samt Inhalt)."""
    parts, last = [], 0
    for _, _, _, outer_start, outer_end in spans(data, name):
        parts.append(data[last:outer_start])
        last = outer_end
    parts.append(data[last:])
    return b"".join(parts)


def attributes(attrs: bytes) -> dict[bytes, bytes]:
    """Die Attribute eines Tags - `x:r` als `r`; linear (ein Name beginnt nie mitten in einem Wort)."""
    return {key.rsplit(b":", 1)[-1]: value for key, value in _ATTR.findall(attrs or b"")}
