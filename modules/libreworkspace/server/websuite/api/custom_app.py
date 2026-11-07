"""Turning a docker-compose.yml or a Git repository into a real module.

An app is a directory. /usr/lib/libre-workspace/modules/<id>/ with a <id>.conf
and a setup_<id>.sh is everything the portal needs -- views_apps._run_action()
sends anything with a local directory to unix.setup_module() rather than to apt,
so a generated module installs, rebuilds and uninstalls like any other app, and
the file, .env and container views come for free.

Deliberately not reusing addon_creator.create_addon(): it renders the user's
compose file through Jinja2 (so {{ }} inside the YAML disappears), runs envsubst
without a variable list (so every $VAR in it becomes empty), and builds paths
and sed calls with os.system from unchecked input. Its templates are the right
blueprint for the content; the mechanics are rebuilt here.

Nothing in this module reaches a shell. Files are written from Python, and every
value that ends up inside a generated script goes through shlex.quote().
"""

import os
import re
import shlex
import stat

from django.utils.translation import gettext as _

from . import addon_configs, app_roots

CADDYFILE = "/etc/caddy/Caddyfile"
TOKEN_DIR = "/etc/libre-workspace/custom-apps"

SOURCES = ("compose", "git")

# Narrower than app_roots.APP_ID on purpose: this id becomes a directory name, a
# file name, a shell word and a Caddy host label all at once.
APP_ID = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
SUBDOMAIN = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
# No @ and no colon-slash outside the scheme: rules out git@host:path and
# file://, and anything a shell would look at twice.
GIT_URL = re.compile(r"^https://[A-Za-z0-9._~\-]+(:[0-9]{1,5})?/[A-Za-z0-9._~/\-]{1,400}$")
GIT_REF = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
GIT_TOKEN = re.compile(r"^[A-Za-z0-9_.-]{1,200}$")
REL_PATH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}$")
SAFE_TEXT = re.compile(r"^[^\x00-\x1f\x7f]*$")

MAX_COMPOSE_BYTES = 256 * 1024


def _instance(app_id: str) -> str:
    return f"/root/{app_id}"


def _module(app_id: str) -> str:
    return os.path.join(app_roots.MODULES_DIR, app_id)


def token_path(app_id: str) -> str:
    return os.path.join(TOKEN_DIR, f"{app_id}.token")


# --------------------------------------------------------------------------- #
# Checking
# --------------------------------------------------------------------------- #


def _caddy_lines() -> list:
    try:
        with open(CADDYFILE, "r", encoding="utf-8", errors="replace") as handle:
            return handle.readlines()
    except OSError:
        return []


def _subdomain_taken(label: str) -> bool:
    return any(line.lstrip().startswith(f"{label}.") for line in _caddy_lines())


def _port_taken(port: int) -> bool:
    """A reverse_proxy already pointing at this port belongs to another app."""
    needle = f":{port}"
    for line in _caddy_lines():
        stripped = line.strip()
        if not stripped.startswith("reverse_proxy"):
            continue
        for word in stripped.split():
            if word.endswith(needle) or word.endswith(needle + "/"):
                return True
    return False


def _known_ids() -> set:
    """Every id the portal already knows, directory or not.

    get_software_modules() carries a fixed list of system modules whose
    directory may be missing on this machine; taking one of those ids would
    shadow a real module later.
    """
    ids = set()
    addon_configs.fresh()
    try:
        import unix.unix_scripts.unix as unix

        ids = {module["id"] for module in unix.get_software_modules() if module.get("id")}
    except Exception:  # noqa: BLE001 - a broken module list must not block creation
        pass
    try:
        ids |= set(os.listdir(app_roots.MODULES_DIR))
    except OSError:
        pass
    return ids


def _check_compose(text: str, errors: dict) -> None:
    if len(text.encode("utf-8")) > MAX_COMPOSE_BYTES:
        errors["compose"] = [_("Die Datei ist größer als 256 KiB.")]
        return
    try:
        import yaml  # provided by drf-spectacular; guarded so a slim install still works
    except ImportError:
        return
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError as error:
        errors["compose"] = [_("Kein gültiges YAML: %(error)s") % {"error": str(error)[:200]}]
        return
    if not isinstance(parsed, dict) or "services" not in parsed:
        errors["compose"] = [_("Es fehlt der Abschnitt 'services'.")]


def validate(spec: dict) -> dict:
    """Field errors in the shape ApiError.fields expects. Empty means fine."""
    errors: dict = {}

    app_id = (spec.get("id") or "").strip()
    if not APP_ID.match(app_id):
        errors["id"] = [
            _("Nur Kleinbuchstaben, Ziffern und Bindestriche, beginnend mit einem Buchstaben.")
        ]
    elif app_id in _known_ids():
        errors["id"] = [_("Diese Kennung ist schon vergeben.")]

    for field, required, limit in (("name", True, 100), ("description", False, 200), ("author", False, 100)):
        value = (spec.get(field) or "").strip()
        if required and not value:
            errors[field] = [_("Pflichtfeld.")]
        elif len(value) > limit:
            errors[field] = [_("Höchstens %(limit)d Zeichen.") % {"limit": limit}]
        elif not SAFE_TEXT.match(value):
            errors[field] = [_("Steuerzeichen sind nicht erlaubt.")]

    source = spec.get("source")
    if source not in SOURCES:
        errors["source"] = [_("Unbekannte Quelle.")]
    elif source == "compose":
        compose = spec.get("compose") or ""
        if not compose.strip():
            errors["compose"] = [_("Pflichtfeld.")]
        else:
            _check_compose(compose, errors)
    else:
        url = (spec.get("git_url") or "").strip()
        if not GIT_URL.match(url):
            errors["git_url"] = [_("Es wird eine https://-Adresse ohne Sonderzeichen erwartet.")]
        ref = (spec.get("git_ref") or "").strip()
        if ref and not GIT_REF.match(ref):
            errors["git_ref"] = [_("Ungültiger Zweig oder Tag.")]
        path = (spec.get("git_path") or "docker-compose.yml").strip()
        if not REL_PATH.match(path) or ".." in path.split("/"):
            errors["git_path"] = [_("Relativer Pfad ohne '..' erwartet.")]
        token = spec.get("git_token") or ""
        if token and not GIT_TOKEN.match(token):
            errors["git_token"] = [_("Der Token enthält unerlaubte Zeichen.")]

    if spec.get("expose"):
        label = (spec.get("subdomain") or "").strip()
        if not SUBDOMAIN.match(label):
            errors["subdomain"] = [_("Nur Kleinbuchstaben, Ziffern und Bindestriche.")]
        elif _subdomain_taken(label):
            errors["subdomain"] = [_("Diese Adresse wird schon benutzt.")]

        port = spec.get("port")
        if not isinstance(port, int) or not 1 <= port <= 65535:
            errors["port"] = [_("Port zwischen 1 und 65535 erwartet.")]
        elif _port_taken(port):
            errors["port"] = [_("Dieser Port wird schon von einer anderen App bedient.")]

    for field in ("ram_mb", "disk_mb"):
        value = spec.get(field)
        if value is not None and (not isinstance(value, int) or not 0 <= value <= 1_000_000):
            errors[field] = [_("Zahl zwischen 0 und 1000000 erwartet.")]

    return errors


# --------------------------------------------------------------------------- #
# The generated files
# --------------------------------------------------------------------------- #

HEADER = """#!/bin/bash
# Vom Portal erzeugt (Eigene App). Diese Datei darf angepasst werden -- das
# Portal merkt sich Änderungen und spielt sie vor jeder Installation zurück.
# Verfügbar sind $DOMAIN, $IP, $ADMIN_PASSWORD und $LDAP_DC.
"""

# Feeding the token through a credential helper keeps it out of .git/config --
# otherwise it would sit in plain text in a file the portal's file browser shows.
GIT_HELPER = """
TOKEN_FILE={token_file}
git_lw() {{
    if [ -r "$TOKEN_FILE" ]; then
        git -c credential.helper='!f() {{ echo username=x-access-token; echo "password=$(cat '"$TOKEN_FILE"')"; }}; f' "$@"
    else
        git "$@"
    fi
}}
"""


def _caddy_block(label: str, port: int) -> str:
    # SED_DOMAIN is replaced by the setup script; the same trick onlyoffice uses.
    return f"{label}.SED_DOMAIN {{\n    #tls internal\n    reverse_proxy localhost:{port}\n}}\n\n"


def _cleanup_trap(spec: dict, app_id: str, instance: str, compose: str) -> str:
    """Undo everything a half-finished setup left behind.

    /root/<id> existing is what the portal reads as "installed". Without this an
    aborted setup would leave an app that claims to be installed, is no longer
    offered for installation and cannot be deleted either -- plus a container,
    a hosts entry and a webserver block nobody cleans up.
    """
    address = ""
    if spec.get("expose"):
        label = shlex.quote(spec["subdomain"])
        address = f"""    libre-workspace-remove-webserver-entry {label}.$DOMAIN >/dev/null 2>&1 || true
    libre-workspace-deregister-domain {label}.$DOMAIN >/dev/null 2>&1 || true
"""
    return f"""
aufraeumen() {{
    docker compose --ansi never -f {compose} down --volumes >/dev/null 2>&1 || true
{address}    rm -rf {instance}
}}
trap aufraeumen ERR
"""


def _expose_lines(spec: dict) -> str:
    if not spec.get("expose"):
        return ""
    label = shlex.quote(spec["subdomain"])
    return f"""
libre-workspace-register-domain {label}.$DOMAIN || true
cat Caddyfile >> /etc/caddy/Caddyfile
sed -i "s/SED_DOMAIN/$DOMAIN/g" /etc/caddy/Caddyfile
if [ "$DOMAIN" = "int.de" ]; then
    sed -i "s/#tls internal/tls internal/g" /etc/caddy/Caddyfile
fi
# Reload statt restart: ein Neustart bindet die Ports neu und scheitert, solange
# der alte Prozess sie noch hält. Und ein Caddy-Schluckauf darf die Installation
# nicht einreißen -- der Eintrag steht in der Datei und greift beim nächsten Mal.
systemctl reload caddy 2>/dev/null || systemctl restart caddy || \
    echo "Achtung: Caddy konnte nicht neu geladen werden. Eintrag steht in /etc/caddy/Caddyfile, bitte 'systemctl reload caddy' ausfuehren." >&2
"""


def _compose_file(spec: dict, app_id: str) -> str:
    """Where docker compose finds the file once the app is installed."""
    if spec["source"] == "compose":
        return f"{_instance(app_id)}/docker-compose.yml"
    return f"{_instance(app_id)}/{spec.get('git_path') or 'docker-compose.yml'}"


def _env_lines(instance: str) -> str:
    """
    $DOMAIN und $IP in die .env neben der Compose-Datei - docker compose setzt daraus ${DOMAIN} ein,
    auch beim naechtlichen Update, dem die Variablen fehlen. Eine vorhandene Angabe bleibt.
    """
    return (f"grep -q '^DOMAIN=' {instance}/.env 2>/dev/null || "
            f"printf 'DOMAIN=%s\\nIP=%s\\n' \"$DOMAIN\" \"$IP\" >> {instance}/.env\n")


def _setup(spec: dict, app_id: str) -> str:
    instance = shlex.quote(_instance(app_id))
    compose = shlex.quote(_compose_file(spec, app_id))
    body = [
        HEADER,
        "set -e\n",
        # /root/<id> existing is what the portal reads as "installed". Without
        # this an aborted setup would leave an app that claims to be installed,
        # cannot be offered for installation again and cannot be deleted either.
        _cleanup_trap(spec, app_id, instance, compose),
    ]

    if spec["source"] == "compose":
        body.append(f"""
mkdir -p {instance}
# Unverändert kopiert: kein envsubst, das würde jedes $VAR im Compose löschen.
cp docker-compose.yml {instance}/docker-compose.yml
{_env_lines(instance)}docker compose --ansi never --progress plain -f {compose} pull
docker compose --ansi never --progress plain -f {compose} up -d
""")
    else:
        url = shlex.quote(spec["git_url"])
        ref = (spec.get("git_ref") or "").strip()
        branch = f"--branch {shlex.quote(ref)} " if ref else ""
        body.append(GIT_HELPER.format(token_file=shlex.quote(token_path(app_id))))
        body.append(f"""
command -v git >/dev/null || {{ echo "git ist nicht installiert." >&2; exit 1; }}
rm -rf {instance}
git_lw clone --depth 1 {branch}{url} {instance}
{_env_lines(instance)}docker compose --ansi never --progress plain -f {compose} up -d --build
""")

    body.append(_expose_lines(spec))
    body.append("\ntrap - ERR\n")
    return "".join(body)


def _remove(spec: dict, app_id: str) -> str:
    instance = shlex.quote(_instance(app_id))
    compose = shlex.quote(_compose_file(spec, app_id))
    lines = [
        HEADER,
        "# Bewusst ohne set -e: Aufräumen soll so weit kommen wie möglich.\n",
        f"""
if [ -f {compose} ]; then
    docker compose --ansi never --progress plain -f {compose} down --volumes || true
fi
""",
    ]
    if spec.get("expose"):
        label = shlex.quote(spec["subdomain"])
        lines.append(f"""
libre-workspace-remove-webserver-entry {label}.$DOMAIN || true
libre-workspace-deregister-domain {label}.$DOMAIN || true
systemctl reload caddy 2>/dev/null || systemctl restart caddy || true
""")
    lines.append(f"\nrm -rf {instance}\n")
    return "".join(lines)


def _legacy_rebuild(app_id: str) -> str:
    """What build() wrote before v0.6: remove (down --volumes, rm -rf) + setup.

    Kept only to recognise an untouched old script, see upgrade_rebuild().
    """
    return HEADER + f"\n. remove_{app_id}.sh\n. setup_{app_id}.sh\n"


def _rebuild_from_update(update_script: str) -> str:
    """Rebuild = the update script with recreated containers.

    Never `down --volumes` or `rm -rf`: the app's data has to survive. An app
    that is not installed yet has no instance directory and is left alone, as
    the update script does.
    """
    out = []
    for line in update_script.splitlines():
        if line.startswith("# Läuft nachts") or line.startswith("# $DOMAIN und $IP"):
            continue
        if re.search(r" up -d( --build)?$", line):
            line += " --force-recreate"
        out.append(line)
    return "\n".join(out) + "\n"


def _rebuild(spec: dict, app_id: str) -> str:
    return _rebuild_from_update(_update(spec, app_id))


def upgrade_rebuild(app_id: str) -> bool:
    """Replace an untouched pre-v0.6 rebuild script with the data-preserving one.

    Only if it is exactly what the portal generated back then -- an
    administrator's own version is left as it is. Returns True if rewritten.
    """
    module = _module(app_id)
    rebuild = os.path.join(module, f"rebuild_{app_id}.sh")
    update = os.path.join(module, f"update_{app_id}.sh")
    try:
        with open(rebuild, "r", encoding="utf-8") as handle:
            if handle.read() != _legacy_rebuild(app_id):
                return False
        with open(update, "r", encoding="utf-8") as handle:
            new = _rebuild_from_update(handle.read())
    except OSError:
        return False
    _write(rebuild, new, executable=True)
    return True


def _update(spec: dict, app_id: str) -> str:
    instance = shlex.quote(_instance(app_id))
    compose = shlex.quote(_compose_file(spec, app_id))
    lines = [
        HEADER,
        "# Läuft nachts aus update_everything.sh, das libre-workspace.conf lädt --\n"
        "# $DOMAIN und $IP stehen hier also nicht zur Verfügung.\n",
        f"[ -d {instance} ] || exit 0\n",
    ]
    if spec["source"] == "compose":
        lines.append(f"""
docker compose --ansi never --progress plain -f {compose} pull
docker compose --ansi never --progress plain -f {compose} up -d
""")
    else:
        lines.append(GIT_HELPER.format(token_file=shlex.quote(token_path(app_id))))
        lines.append(f"""
git_lw -C {instance} pull --ff-only
docker compose --ansi never --progress plain -f {compose} up -d --build
""")
    return "".join(lines)


def _conf(spec: dict, app_id: str, author: str) -> str:
    """The flat key="value" format get_config_of_addon() parses.

    No system_module: that flag would make the app undeletable, keep it from
    getting an icon and keep it off the desktop.
    """
    label = spec["subdomain"] if spec.get("expose") else ""
    fields = [
        ("id", app_id),
        ("name", spec["name"].strip()),
        ("description", (spec.get("description") or "").strip()),
        ("author", (spec.get("author") or author or "").strip()),
        ("url", label),
        ("root_disk_space_mb", str(spec.get("disk_mb") or 0)),
        ("ram_mb", str(spec.get("ram_mb") or 0)),
        ("disable_iframe", "true" if spec.get("disable_iframe") else "false"),
        # Marks what the portal itself generated and may therefore delete again.
        ("custom_app", "true"),
    ]
    # Quotes would end the value early; the format has no escaping.
    return "".join(f'{key}="{value.replace(chr(34), "")}"\n' for key, value in fields)


ICON_COLORS = ("#2563eb", "#7c3aed", "#0891b2", "#059669", "#d97706", "#dc2626")


def _icon(app_id: str, name: str) -> str:
    """A placeholder icon.

    Not cosmetic: cards.py builds the tile image path from the icon's extension,
    so without any image file the desktop tile points at "<id>." and shows a
    broken image.
    """
    initial = (name.strip() or app_id)[0].upper()
    colour = ICON_COLORS[sum(app_id.encode()) % len(ICON_COLORS)]
    safe = initial.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
        f'<rect width="256" height="256" rx="48" fill="{colour}"/>'
        '<text x="128" y="128" fill="#ffffff" font-family="system-ui,sans-serif" '
        f'font-size="132" font-weight="600" text-anchor="middle" dominant-baseline="central">{safe}</text>'
        "</svg>\n"
    )


# --------------------------------------------------------------------------- #
# Writing
# --------------------------------------------------------------------------- #


def _write(path: str, text: str, executable: bool = False) -> None:
    app_roots.write_atomic(path, text.encode("utf-8"))
    # write_atomic goes through mkstemp, which creates 0600. Every other module
    # ships world-readable files, and a 0600 .conf would be unreadable to
    # anything that is not root.
    os.chmod(path, 0o755 if executable else 0o644)


def build(spec: dict, author: str) -> str | None:
    """Create the module directory. Returns an error message or None.

    The caller has already run validate(); this only fails on the filesystem.
    """
    app_id = spec["id"].strip()
    module = _module(app_id)

    # Belt and braces: the id was checked, but this directory is about to be
    # created from it.
    if app_roots.resolve(os.path.realpath(app_roots.MODULES_DIR), app_id) is None:
        return _("Ungültige Kennung.")
    if os.path.exists(module):
        return _("Diese App gibt es schon.")

    try:
        os.makedirs(module, exist_ok=True)

        _write(os.path.join(module, f"{app_id}.conf"), _conf(spec, app_id, author))
        _write(os.path.join(module, f"setup_{app_id}.sh"), _setup(spec, app_id), executable=True)
        _write(os.path.join(module, f"remove_{app_id}.sh"), _remove(spec, app_id), executable=True)
        _write(os.path.join(module, f"rebuild_{app_id}.sh"), _rebuild(spec, app_id), executable=True)
        _write(os.path.join(module, f"update_{app_id}.sh"), _update(spec, app_id), executable=True)
        _write(os.path.join(module, f"{app_id}.svg"), _icon(app_id, spec["name"]))

        if spec["source"] == "compose":
            _write(os.path.join(module, "docker-compose.yml"), spec["compose"])
        if spec.get("expose"):
            _write(os.path.join(module, "Caddyfile"), _caddy_block(spec["subdomain"], spec["port"]))

        # A compose file somewhere other than /root/<id>/docker-compose.yml has
        # to be declared, otherwise the container section cannot find it.
        relative = spec.get("git_path") or "docker-compose.yml"
        if spec["source"] == "git" and relative != "docker-compose.yml":
            import json

            os.makedirs(os.path.join(module, "portal"), exist_ok=True)
            _write(
                os.path.join(module, "portal", "manifest.json"),
                json.dumps(
                    {"manifest_version": 1, "compose": {"root": "instance", "path": relative}},
                    indent=2,
                )
                + "\n",
            )

        token = (spec.get("git_token") or "").strip()
        if spec["source"] == "git" and token:
            _write_token(app_id, token)
    except OSError as error:
        _cleanup(app_id)
        return str(error)

    _refresh(app_id)
    return None


def _write_token(app_id: str, token: str) -> None:
    """Outside both file roots on purpose: the file browser must never see it."""
    os.makedirs(TOKEN_DIR, exist_ok=True)
    os.chmod(TOKEN_DIR, stat.S_IRWXU)
    path = token_path(app_id)
    app_roots.write_atomic(path, (token + "\n").encode("utf-8"))
    os.chmod(path, 0o600)


def _cleanup(app_id: str) -> None:
    import shutil

    module = _module(app_id)
    if os.path.isdir(module):
        shutil.rmtree(module, ignore_errors=True)
    try:
        os.unlink(token_path(app_id))
    except OSError:
        pass


def forget_token(app_id: str) -> None:
    """Called when the app is deleted; the module directory goes with it."""
    try:
        os.unlink(token_path(app_id))
    except OSError:
        pass


def _refresh(app_id: str) -> None:
    """What _install_addon_sync() does after putting a module in place.

    Clearing the config cache only reaches this gunicorn worker; the others
    notice through addon_configs.fresh(), which compares the module files.
    """
    addon_configs.forget()
    try:
        import unix.unix_scripts.unix as unix

        unix.update_static_module_icons()
        unix.queue_iframe_adjustment()
    except Exception:  # noqa: BLE001 - the module exists; this is only housekeeping
        pass


def is_custom(app_id: str) -> bool:
    """Whether the portal generated this app and may therefore delete it."""
    from .views_apps import _read_conf

    return _read_conf(app_id).get("custom_app") == "true"
