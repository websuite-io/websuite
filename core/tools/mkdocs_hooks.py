"""
MkDocs-Hook: Links aus der Doku in den Code zeigen in der gebauten Seite auf Forgejo.

Im Markdown bleiben sie relativ (`../../core/frontend/api/db.ts`), damit sie im Editor
und in der Forgejo-Ansicht klickbar sind. MkDocs kennt aber nur, was unter
`docs/` liegt und nicht ausgeschlossen ist — alles andere (Quellcode, Ordner,
`quelle/`) wird beim Bauen auf `<repo_url>/src/branch/main/<pfad>` umgeschrieben.
Zeilenanker wie `#L30-L43` versteht Forgejo, sie bleiben stehen.
"""
import json
import logging
import posixpath
import re
from pathlib import Path

log = logging.getLogger("mkdocs.hooks.versions")

BRANCH = "main"
# Die Wurzel des Repositorys - die Konfigurationen liegen in core/ und products/<name>/, nicht dort.
REPO_ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"(\]\()([^)\s]+)(\))")
FENCE = re.compile(r"^(```|~~~)")


def on_page_markdown(markdown, page, config, files):
    collect_changes(markdown, page)
    check_versions(markdown, page.file.src_uri, REPO_ROOT)
    docs_dir = Path(config["docs_dir"]).resolve()
    repo_root = REPO_ROOT
    page_dir = (docs_dir / page.file.src_uri).parent
    base = config["repo_url"].rstrip("/") + f"/src/branch/{BRANCH}/"

    def rewrite(m):
        target = m.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith(("#", "/")):
            return m.group(0)
        path, _, anchor = target.partition("#")
        resolved = (page_dir / path).resolve()
        inside = resolved.is_relative_to(docs_dir)
        if inside and resolved.is_file():
            rel = resolved.relative_to(docs_dir).as_posix()
            if files.get_file_from_path(rel) is not None:
                return m.group(0)
        try:
            rel = resolved.relative_to(repo_root).as_posix()
        except ValueError:
            return m.group(0)
        url = base + posixpath.normpath(rel) + ("#" + anchor if anchor else "")
        return m.group(1) + url + m.group(3)

    out, in_fence = [], False
    for line in markdown.split("\n"):
        if FENCE.match(line.lstrip()):
            in_fence = not in_fence
        out.append(line if in_fence else LINK.sub(rewrite, line))
    return "\n".join(out)


# --- Was ist neu -------------------------------------------------------------
#
# Jede Versionsseite (Core `roadmap/vX-Y/index.md`, Modul `module/<name>/roadmap/vX-Y/index.md`)
# beginnt mit „## Neu in dieser Version“ - Zeilen der Form `- **Neu:** …`, `- **Geändert:** …`,
# `- **Behoben:** …`. Dieselben Zeilen zeigt die App nach einem Update im Fenster „Neu in …“:
# der Hook schreibt sie nach `build/docs/neu.json` - ein Text, zwei Orte. Zeilen unter
# „### Backend“ (nur für Entwickler und Betrieb) tragen `"area": "backend"`; das Fenster zeigt sie
# zugeklappt am Ende.

VERSION_PAGE = re.compile(r"^(?:module/(?P<part>[a-z0-9_-]+)/)?roadmap/v(?P<version>\d+(?:-\d+)+)/index\.md$")
NEW_HEADING = re.compile(r"^##\s+Neu in dieser Version\s*$")
BACKEND_HEADING = re.compile(r"^###\s+Backend\s*$")
NEW_ITEM = re.compile(r"^[-*]\s+\*\*(?P<kind>Neu|Geändert|Behoben|Sicherheit):\*\*\s+(?P<text>.+)$")
KINDS = {"Neu": "new", "Geändert": "changed", "Behoben": "fixed", "Sicherheit": "security"}

#: Wo der Ordner der Doku anders heisst als das Modul (`docs/module/skript` - Modul `scripts`).
DOC_FOLDER_TO_MODULE = {"skript": "scripts", "kunden-portal": "kundenportal"}

_changes: dict = {}


def new_in_version(markdown: str) -> list[dict]:
    """Die Zeilen unter „## Neu in dieser Version“ - bis zur nächsten Überschrift."""
    items, inside, backend = [], False, False
    for line in markdown.splitlines():
        if NEW_HEADING.match(line):
            inside = True
            continue
        if inside and BACKEND_HEADING.match(line):
            backend = True
            continue
        if inside and line.startswith("#"):
            break
        if inside:
            m = NEW_ITEM.match(line.strip())
            if m:
                text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", m.group("text"))  # Links: nur der Text
                item = {"kind": KINDS[m.group("kind")], "text": text.replace("`", "")}
                if backend:
                    item["area"] = "backend"
                items.append(item)
    return items


def collect_changes(markdown, page):
    m = VERSION_PAGE.match(page.file.src_uri)
    if not m:
        return
    items = new_in_version(markdown)
    if items:
        part = m.group("part") or "core"
        part = DOC_FOLDER_TO_MODULE.get(part, part)
        version = m.group("version").replace("-", ".")
        _changes.setdefault(part, {})[version] = {"items": items, "page": page.file.src_uri.rsplit("index.md", 1)[0]}


def on_post_build(config):
    import json

    Path(config["site_dir"], "neu.json").write_text(json.dumps(_changes, ensure_ascii=False, indent=1), encoding="utf-8")


# --- Aktuelle Version --------------------------------------------------------
#
# Jede Modulseite, die Roadmap jedes Moduls und die Roadmap des Core nennen die aktuelle
# Version in einer Form: `**Aktuelle Version:** v0.4.0 (Release)` - `(Beta)`, solange die
# Version noch nicht abgeschlossen ist. Die Übersicht der Module (`module/index.md`) nennt sie
# in ihrer Spalte. Die Nummer muss zu `module.json` bzw. `core/core.json` passen, bei Modulen auch
# „(Beta)“ oder „(Release)“ zu `stage` in `module.json` (fehlt es, gilt Release) - der Store zeigt
# daraus „Beta“. Sonst meldet der Bau eine Warnung, und `mkdocs build --strict` schlägt fehl.

CURRENT = re.compile(r"\*\*Aktuelle Version:\*\* v(?P<version>\d+\.\d+\.\d+(?:\.\d+)?) \((?P<stage>Release|Beta|Alpha)\)")
MODULE_PAGE = re.compile(r"^module/(?P<folder>[a-z0-9_-]+)/(?:roadmap/)?index\.md$")
OVERVIEW_ROW = re.compile(r"^\| \[[^\]]+\]\((?P<folder>[a-z0-9_-]+)/index\.md\) \|[^|]*\| (?P<cell>[^|]*) \|", re.M)


def code_version(root: Path, folder: str | None) -> str | None:
    """Die Version im Code - `None`, wenn es (noch) keinen Code gibt."""
    if folder is None:
        path = root / "core" / "core.json"
    else:
        path = root / "modules" / DOC_FOLDER_TO_MODULE.get(folder, folder) / "module.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return None


def code_stage(root: Path, folder: str | None) -> str | None:
    """„Alpha“, „Beta“ oder „Release“ aus `module.json` - `None` beim Core und ohne Code."""
    if folder is None:
        return None
    path = root / "modules" / DOC_FOLDER_TO_MODULE.get(folder, folder) / "module.json"
    try:
        stage = json.loads(path.read_text(encoding="utf-8")).get("stage")
        return {"beta": "Beta", "alpha": "Alpha"}.get(stage, "Release")
    except (OSError, ValueError):
        return None


def check_versions(markdown: str, src_uri: str, root: Path) -> None:
    if src_uri == "module/index.md":
        for row in OVERVIEW_ROW.finditer(markdown):
            version = code_version(root, row.group("folder"))
            stage = code_stage(root, row.group("folder"))
            if version and row.group("cell").strip() != f"v{version} ({stage})":
                log.warning("%s: %s steht mit %r, im Code v%s (%s)", src_uri, row.group("folder"),
                            row.group("cell").strip(), version, stage)
        return
    if src_uri == "roadmap/index.md":
        folder = None
    else:
        m = MODULE_PAGE.match(src_uri)
        if not m:
            return
        folder = m.group("folder")
    version = code_version(root, folder)
    if version is None:
        return
    found = CURRENT.search(markdown)
    if found is None:
        log.warning("%s: es fehlt „**Aktuelle Version:** v%s (Release)“", src_uri, version)
    elif found.group("version") != version:
        log.warning("%s: Aktuelle Version v%s, im Code v%s", src_uri, found.group("version"), version)
    elif (stage := code_stage(root, folder)) and found.group("stage") != stage:
        log.warning("%s: Aktuelle Version (%s), in module.json %s", src_uri, found.group("stage"), stage)

