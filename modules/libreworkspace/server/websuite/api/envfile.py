"""Reading and writing a KEY=VALUE file without losing what surrounds it.

An app's .env is hand-maintained: setup_jitsi.sh appends to it with echo, the
OIDC helper greps it, and the comments in it explain what the keys do. So the
form in the portal must not rewrite the file -- it replaces the value part of
the lines the user actually changed and leaves every other byte alone, line
endings included.
"""

import re
from dataclasses import dataclass, field

# Leading whitespace and an optional "export", the key, then everything after
# the first "=". Anything that does not match is preserved verbatim.
ENTRY = re.compile(r"^(\s*(?:export\s+)?)([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
# An unquoted value ends at a comment that is separated by whitespace.
INLINE_COMMENT = re.compile(r"(\s+#.*)$")
# Values made only of these need no quoting at all.
BARE = re.compile(r"^[A-Za-z0-9_./:@%+,=-]*$")


@dataclass
class Line:
    kind: str  # "entry" | "comment" | "blank" | "other"
    eol: str = "\n"
    raw: str = ""  # the body for everything but entries
    prefix: str = ""  # indentation plus an optional "export "
    key: str | None = None
    value: str | None = None
    quote: str | None = None
    suffix: str = ""  # an inline comment, kept as written
    comments: list = field(default_factory=list)  # comment block directly above


def _split_eol(raw: str) -> tuple[str, str]:
    for eol in ("\r\n", "\n", "\r"):
        if raw.endswith(eol):
            return raw[: -len(eol)], eol
    return raw, ""


def _unquote(rest: str) -> tuple[str, str | None, str]:
    """(value, quote character or None, trailing text kept as written)."""
    stripped = rest.lstrip()
    lead = rest[: len(rest) - len(stripped)]

    for quote in ('"', "'"):
        if not stripped.startswith(quote):
            continue
        # Walk to the closing quote; inside double quotes a backslash escapes.
        index, out, escaped = 1, [], False
        while index < len(stripped):
            char = stripped[index]
            if escaped:
                out.append(char)
                escaped = False
            elif quote == '"' and char == "\\":
                escaped = True
            elif char == quote:
                return "".join(out), quote, stripped[index + 1 :]
            else:
                out.append(char)
            index += 1
        break  # unterminated quote: treat the line as unquoted

    match = INLINE_COMMENT.search(stripped)
    if match:
        return lead + stripped[: match.start()], None, match.group(1)
    return lead + stripped, None, ""


def _quote(value: str, previous: str | None) -> str:
    """Render a value, keeping the file's existing style where it still fits."""
    if previous == "'" and "'" not in value:
        return f"'{value}'"
    if previous == '"':
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        escaped = escaped.replace("$", "\\$").replace("`", "\\`")
        return f'"{escaped}"'

    if BARE.match(value):
        return value
    if "'" not in value:
        # Single quotes: nothing inside is expanded when the file is sourced.
        return f"'{value}'"
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    escaped = escaped.replace("$", "\\$").replace("`", "\\`")
    return f'"{escaped}"'


def parse_env(text: str) -> list[Line]:
    lines: list[Line] = []
    pending: list[str] = []

    for raw in text.splitlines(keepends=True):
        body, eol = _split_eol(raw)

        if not body.strip():
            lines.append(Line(kind="blank", raw=body, eol=eol))
            pending = []
            continue

        if body.lstrip().startswith("#"):
            lines.append(Line(kind="comment", raw=body, eol=eol))
            pending.append(body.strip())
            continue

        match = ENTRY.match(body)
        if not match:
            lines.append(Line(kind="other", raw=body, eol=eol))
            pending = []
            continue

        prefix, key, rest = match.groups()
        value, quote, suffix = _unquote(rest)
        lines.append(
            Line(
                kind="entry",
                eol=eol,
                prefix=prefix,
                key=key,
                value=value,
                quote=quote,
                suffix=suffix,
                comments=pending,
            )
        )
        pending = []

    return lines


def render(lines: list[Line]) -> str:
    out = []
    for line in lines:
        if line.kind == "entry":
            out.append(f"{line.prefix}{line.key}={_quote(line.value, line.quote)}{line.suffix}{line.eol}")
        else:
            out.append(f"{line.raw}{line.eol}")
    return "".join(out)


def keys_of(lines: list[Line]) -> list[str]:
    """Every key, in file order. A key written twice is listed once."""
    seen, order = set(), []
    for line in lines:
        if line.kind == "entry" and line.key not in seen:
            seen.add(line.key)
            order.append(line.key)
    return order


def values_of(lines: list[Line]) -> dict:
    """Current value per key. A later line wins, as it would when sourced."""
    return {line.key: line.value for line in lines if line.kind == "entry"}


def entries_of(lines: list[Line]) -> list[dict]:
    """The API shape: key, value and the comment block written above it."""
    out, seen = [], set()
    for line in lines:
        if line.kind != "entry" or line.key in seen:
            continue
        seen.add(line.key)
        out.append(
            {
                "key": line.key,
                "value": line.value,
                "comment": "\n".join(line.comments) or None,
            }
        )
    return out


def apply_values(lines: list[Line], values: dict, allow_new: bool = False) -> tuple[list[Line], list]:
    """Set the given keys. Returns (lines, keys that do not exist in the file).

    Only the value part of a matching line changes; a key written twice is
    updated on its last line, which is the one that would win when sourced.
    """
    present = {line.key for line in lines if line.kind == "entry"}
    unknown = [key for key in values if key not in present]

    for line in reversed(lines):
        if line.kind != "entry" or line.key not in values:
            continue
        if line.key in present:
            line.value = values[line.key]
            present.discard(line.key)  # only the last occurrence is rewritten

    if allow_new and unknown:
        eol = next((l.eol for l in reversed(lines) if l.eol), "\n")
        if lines and lines[-1].kind != "blank" and not lines[-1].eol:
            lines[-1].eol = eol
        for key in unknown:
            lines.append(Line(kind="entry", eol=eol, key=key, value=values[key]))
        unknown = []

    return lines, unknown
