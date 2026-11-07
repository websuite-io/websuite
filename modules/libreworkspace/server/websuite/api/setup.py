"""First-time setup of a fresh Libre Workspace, for the websuite installer.

Re-expresses the old wizard in welcome/views.py as a small API, but hands the
actual work to the very same upstream script (unix_scripts/general/install.sh)
with the very same environment, so the two installers cannot set a server up
differently. Helpers that encode upstream rules (password policy, NetBIOS
shortening of the domain) are imported, not copied.

What is deliberately different from welcome/views.py:

  * A setup code. Upstream lets whoever opens the page first set the admin
    password. Here the browser has to present a 6-digit code that is shown on
    the server's own screen (the kiosk browser is the only client that gets it
    from the API) and written to the console's login prompt.
  * The installer environment is passed to Popen as its own dict instead of
    being written into os.environ of the gunicorn worker.
  * The admin password is never stored in the session; it travels once, with
    the start request.
  * Progress. install.sh sources its steps (". basics.sh"), so they never show
    up as processes of their own -- but it announces every step with a fixed
    echo line. Its output goes to a log file here and those lines are matched.
"""

import datetime
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import shlex
import shutil
import socket
import subprocess
from dataclasses import dataclass, field

from django.conf import settings

logger = logging.getLogger(__name__)

# Paths are module attributes so tests can point them into a temp directory.
# WEBSUITE_SETUP_STATE_DIR moves the wizard's own files for development, where
# the portal runs as a normal user (the upstream flag file stays where it is).
STATE_DIR = os.environ.get("WEBSUITE_SETUP_STATE_DIR", "/var/lib/libre-workspace/portal")
FLAG_FILE = "/var/lib/libre-workspace/portal/installation_running"  # created by install.sh
CODE_FILE = os.path.join(STATE_DIR, "websuite_setup_code")
RUN_FILE = os.path.join(STATE_DIR, "websuite_setup.json")
LOG_FILE = os.path.join(STATE_DIR, "websuite_setup.log")
RUN_ENV_FILE = os.path.join(STATE_DIR, "websuite_setup.env")  # deleted by the run itself
# The installation runs as its own systemd unit, outside the portal service:
# install.sh upgrades packages, and a restart of libre-workspace-portal would
# otherwise take the whole installation down with it (KillMode=control-group).
SYSTEMD_UNIT = "websuite-setup"
ENV_FILE = "/etc/libre-workspace/libre-workspace.env"
PORTAL_CONF = "/etc/libre-workspace/portal/portal.conf"
ISSUE_FILE = "/etc/issue.d/websuite-setup.issue"
# Found relative to this file, which ships at /usr/lib/libre-workspace/portal/websuite/api/.
_PORTAL_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODULES_DIR = os.path.join(os.path.dirname(_PORTAL_DIR), "modules")
GENERAL_DIR = os.path.join(_PORTAL_DIR, "unix", "unix_scripts", "general")
# Runs upstream's install.sh unchanged and then switches the portal to the WebSuite.
INSTALL_SCRIPT = os.path.join(_PORTAL_DIR, "websuite", "setup_install.sh")
DRY_RUN_SCRIPT = os.path.join(_PORTAL_DIR, "websuite", "setup_dryrun.sh")

LOCAL_DOMAIN = "int.de"
LITE_PORT = 23816
WEBSUITE_PORT = 23817  # portal only: the WebSuite next to the old portal

# Same list as welcome/views.py:14 -- what a private (int.de) server answers to.
SUBDOMAINS = ["cloud", "office", "portal", "la", "chat", "meet", "element", "matrix", "desktop", "webmail"]

# Apps the installer offers, in install.sh's order. Office suites are a choice
# of their own and only exist together with Nextcloud.
APPS = ["nextcloud", "desktop", "matrix", "jitsi", "xfce", "mail"]
OFFICE = ["collabora", "onlyoffice"]

# What the portal, Redis and the base packages need before any app (estimate).
BASE_RAM_MB = 800
BASE_DISK_MB = 4000

# The echo lines install.sh prints before each step, in its order.
STEP_MARKERS = [
    ("basics", "Doing installations basics..."),
    ("redis", "Setting up redis..."),
    ("samba_dc", "Doing samba dc installation..."),
    ("https", "Setting up internal https..."),
    ("nextcloud", "Nextcloud installation..."),
    ("collabora", "Collabora installation..."),
    ("onlyoffice", "Onlyoffice installation..."),
    ("desktop", "Desktop installation..."),
    ("matrix", "Matrix installation..."),
    ("jitsi", "Jitsi installation..."),
    ("xfce", "XFCE installation..."),
    ("mail", "Mail stack installation..."),
    ("finish", "Setting up the rest of the libre-workspace..."),
    ("websuite", "Setting up WebSuite..."),  # setup_install.sh, after install.sh
]
END_MARKER = "End of WebSuite installation"
# install.sh reports a step that ended with a non-zero code but carried on.
STEP_FAILED = re.compile(r"^STEP FAILED: (\w+)", re.M)
REBOOT_MARKER = "Rebooting..."

LOG_TAIL_LINES = 80

DOMAIN_LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


class SetupError(Exception):
    """Something the caller did wrong; ``code`` is the API error code."""

    def __init__(self, code, detail="", fields=None):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail
        self.fields = fields or {}


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #


def is_configured() -> bool:
    """The settings flag is read once at start; setup_rest_of_libre-workspace.sh
    flips it in portal.conf while this process keeps running, so look there too."""
    if getattr(settings, "LINUX_ARBEITSPLATZ_CONFIGURED", False):
        return True
    if is_dry_run():
        # A simulated run never touches portal.conf, so the settings flag is all there is.
        return False
    try:
        with open(PORTAL_CONF, "r", encoding="utf-8") as handle:
            return bool(re.search(r"^\s*export\s+LINUX_ARBEITSPLATZ_CONFIGURED=True\b", handle.read(), re.M))
    except OSError:
        return False


def is_dry_run() -> bool:
    return os.environ.get("WEBSUITE_SETUP_DRY_RUN", "") == "1"


def read_run():
    try:
        with open(RUN_FILE, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def has_started() -> bool:
    return os.path.exists(RUN_FILE) or os.path.exists(FLAG_FILE)


# --------------------------------------------------------------------------- #
# Setup code
# --------------------------------------------------------------------------- #


def get_code() -> str:
    """The code, created on first use. Readable by root only."""
    try:
        with open(CODE_FILE, "r", encoding="utf-8") as handle:
            code = handle.read().strip()
        if re.fullmatch(r"\d{6}", code):
            return code
    except OSError:
        pass

    code = f"{secrets.randbelow(10**6):06d}"
    os.makedirs(os.path.dirname(CODE_FILE), exist_ok=True)
    fd = os.open(CODE_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(code + "\n")
    _announce_code(code)
    return code


def _announce_code(code):
    """Make the code visible to someone in front of the server or on SSH."""
    logger.warning("WebSuite setup code: %s", code)
    try:
        os.makedirs(os.path.dirname(ISSUE_FILE), exist_ok=True)
        with open(ISSUE_FILE, "w", encoding="utf-8") as handle:
            handle.write(f"\nWebSuite setup code / Einrichtungscode: {code}\n\n")
    except OSError:
        pass


def forget_code():
    for path in (CODE_FILE, ISSUE_FILE):
        try:
            os.remove(path)
        except OSError:
            pass


def check_code(candidate: str) -> bool:
    return hmac.compare_digest(str(candidate or "").strip(), get_code())


def client_ip(request) -> str:
    """Caddy replaces any client-sent X-Forwarded-For with the real peer, so its
    first entry is trustworthy behind it. Without the header the request came
    to gunicorn directly, which only listens on localhost."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def is_local_request(request) -> bool:
    """True for the kiosk browser on the server itself."""
    try:
        return ipaddress.ip_address(client_ip(request)).is_loopback
    except ValueError:
        return False


# --------------------------------------------------------------------------- #
# System check
# --------------------------------------------------------------------------- #


def server_ip() -> str:
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5).stdout
        return out.split()[0] if out.split() else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _ram_mb() -> int:
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            match = re.search(r"^MemTotal:\s+(\d+)\s+kB", handle.read(), re.M)
        return int(match.group(1)) // 1024 if match else 0
    except OSError:
        return 0


def _internet() -> bool:
    try:
        with socket.create_connection(("deb.debian.org", 443), timeout=3):
            return True
    except OSError:
        return False


def system_info() -> dict:
    try:
        disk_free_mb = shutil.disk_usage("/").free // (1024 * 1024)
    except OSError:
        disk_free_mb = 0
    return {
        "hostname": socket.gethostname(),
        "ip": server_ip(),
        "cpus": os.cpu_count() or 0,
        "ram_mb": _ram_mb(),
        "disk_free_mb": disk_free_mb,
        "internet": _internet(),
    }


def _read_conf(app_id: str) -> dict:
    folder = os.path.join(MODULES_DIR, app_id)
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".conf"))
        with open(os.path.join(folder, names[0]), "r", encoding="utf-8") as handle:
            return dict(re.findall(r'^(\w+)="?([^"\n]*)"?', handle.read(), re.M))
    except (OSError, IndexError):
        return {}


def _int(value, default=0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def app_catalog() -> list:
    """RAM, disk and subdomains of everything the installer can set up."""
    catalog = []
    for app_id in APPS + OFFICE + ["samba_dc"]:
        conf = _read_conf(app_id)
        catalog.append(
            {
                "id": app_id,
                "ram_mb": _int(conf.get("ram_mb")),
                "disk_mb": _int(conf.get("root_disk_space_mb")),
                "subdomains": [s for s in conf.get("url", "").split(",") if s],
            }
        )
    return catalog


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #


def normalize_domain(value: str) -> str:
    """What people paste: 'https://Cloud.Example.org/', ' example.org.'"""
    value = (value or "").strip().lower()
    value = re.sub(r"^[a-z]+://", "", value)
    value = value.split("/")[0].split("?")[0]
    return value.rstrip(".")


def domain_error(domain: str, allow_port=False):
    """None if usable, otherwise a short error code for the UI."""
    if not domain:
        return "domain_required"
    host, _, port = domain.partition(":")
    if port:
        if not allow_port or not port.isdigit() or not 0 < int(port) < 65536:
            return "domain_invalid"
    try:
        ipaddress.ip_address(host)
        return "domain_is_ip"
    except ValueError:
        pass
    labels = host.split(".")
    if len(labels) < 2 or not all(DOMAIN_LABEL.match(label) for label in labels):
        return "domain_invalid"
    if not labels[-1].isalpha():
        return "domain_invalid"
    if len(labels[-1]) > 12:  # Samba/NetBIOS limit, same rule as welcome.views.check_domain
        return "domain_tld_too_long"
    return None


#: Zeichen, die das Admin-Passwort nie enthalten darf: install.sh sourct die Env-Datei als root,
#: der Wert steht dort in einfachen Anfuehrungszeichen - ein ' darin bricht aus und fuehrt Befehle
#: als root aus (Sicherheits-Review 21.10.2026). shlex.quote ginge auch, aber Libre Workspace liest
#: die Datei an anderen Stellen selbst und nimmt nur die Anfuehrungszeichen ab.
FORBIDDEN_IN_PASSWORD = ("'", "\n", "\r", "\0")


def password_error(password: str) -> str:
    """The upstream rule, plus: no character that would break out of the env file.
    Returns '' when the password is acceptable."""
    import unix.unix_scripts.unix as unix

    if any(char in (password or "") for char in FORBIDDEN_IN_PASSWORD):
        return "Das Passwort darf kein Hochkomma (') und keinen Zeilenumbruch enthalten."
    return unix.password_challenge(password or "")


@dataclass
class SetupConfig:
    language: str = "en"
    apps: list = field(default_factory=list)
    office: str = ""
    access: str = "local"  # local | public | lite_port | lite_domain
    domain: str = ""  # public and lite_domain: the domain the DNS records are set for
    portal_domain: str = ""  # lite_domain: where the old portal answers (portal.<domain>)
    root_domain: str = LOCAL_DOMAIN  # lite: the internal AD domain

    @property
    def is_lite(self) -> bool:
        return not self.apps

    def as_dict(self) -> dict:
        return {
            "language": self.language,
            "apps": list(self.apps),
            "office": self.office,
            "access": self.access,
            "domain": self.domain,
            "portal_domain": self.portal_domain,
            "root_domain": self.root_domain,
        }


def parse_config(data: dict) -> SetupConfig:
    """Validate everything the wizard sends. Raises SetupError with per-field codes."""
    fields = {}
    cfg = SetupConfig()

    cfg.language = data.get("language") if data.get("language") in ("en", "de") else "en"

    apps = data.get("apps") or []
    if not isinstance(apps, list) or any(a not in APPS for a in apps):
        fields["apps"] = "apps_invalid"
        apps = []
    cfg.apps = [a for a in APPS if a in apps]  # install.sh order, no duplicates

    office = data.get("office") or ""
    if office and office not in OFFICE:
        fields["office"] = "office_invalid"
    cfg.office = office if office in OFFICE and "nextcloud" in cfg.apps else ""

    access = data.get("access") or ""
    if cfg.is_lite:
        if access not in ("lite_port", "lite_domain"):
            access = "lite_port"
        cfg.access = access
        if access == "lite_domain":
            base = normalize_domain(data.get("domain", ""))
            if base:
                # The same "@ and *" records as with apps: the WebSuite answers at
                # websuite.<domain>, the old portal at portal.<domain>.
                error = domain_error(base) or ("domain_reserved" if base == LOCAL_DOMAIN else None)
                if error:
                    fields["domain"] = error
                cfg.domain = base
                cfg.portal_domain = f"portal.{base}"
            else:
                cfg.portal_domain = normalize_domain(data.get("portal_domain", ""))
                error = domain_error(cfg.portal_domain, allow_port=True)
                if error:
                    fields["portal_domain"] = error
        cfg.root_domain = normalize_domain(data.get("root_domain", "")) or LOCAL_DOMAIN
        error = domain_error(cfg.root_domain)
        if error:
            fields["root_domain"] = error
    else:
        if access not in ("local", "public"):
            access = "local"
        cfg.access = access
        if access == "public":
            cfg.domain = normalize_domain(data.get("domain", ""))
            error = domain_error(cfg.domain)
            if error:
                fields["domain"] = error
            elif cfg.domain == LOCAL_DOMAIN:
                fields["domain"] = "domain_reserved"

    if fields:
        raise SetupError("validation_failed", fields=fields)
    return cfg


# --------------------------------------------------------------------------- #
# Environment for install.sh
# --------------------------------------------------------------------------- #


def install_env(cfg: SetupConfig, password: str, ip: str) -> dict:
    """The variables welcome.views.installation_running puts into os.environ."""
    from welcome.views import get_ldap_dc, get_shortend_domain

    if cfg.is_lite:
        domain = cfg.root_domain
        custom_access = f":{LITE_PORT}" if cfg.access == "lite_port" else cfg.portal_domain
    elif cfg.access == "public":
        domain = cfg.domain
        custom_access = ""
    else:
        domain = LOCAL_DOMAIN
        custom_access = ""

    if domain == LOCAL_DOMAIN:
        shortend, ldap_dc = LOCAL_DOMAIN, "dc=int,dc=de"
    else:
        shortend, ldap_dc = get_shortend_domain(domain), get_ldap_dc(domain)

    env = {
        "DOMAIN": domain,
        "SHORTEND_DOMAIN": shortend,
        "ADMIN_PASSWORD": password,
        "IP": ip,
        "LDAP_DC": ldap_dc,
        "LANGUAGE_CODE": cfg.language,
        "SAMBA_DC": "samba_dc" if cfg.apps else "",
        "ONLYOFFICE": "onlyoffice" if cfg.office == "onlyoffice" else "",
        "COLLABORA": "collabora" if cfg.office == "collabora" else "",
        "CUSTOM_ACCESS": custom_access,
    }
    for app in APPS:
        env[app.upper()] = app if app in cfg.apps else ""

    # Where setup_install.sh serves the WebSuite; empty means https://<ip>:23817.
    if cfg.access == "lite_port":
        env["WEBSUITE_HOST"] = ""
    elif cfg.access == "lite_domain" and not cfg.domain:
        env["WEBSUITE_HOST"] = ""
    else:
        env["WEBSUITE_HOST"] = f"websuite.{cfg.domain or domain}"
    return env


def write_env_file(env: dict):
    """Same content as welcome.views.installation_running writes; install.sh
    sources it. Root-only, it holds the admin password."""
    if any(char in env["ADMIN_PASSWORD"] for char in FORBIDDEN_IN_PASSWORD):
        # Zweite Mauer - `start` hat es schon abgelehnt (`password_error`).
        raise ValueError("ADMIN_PASSWORD enthält ein verbotenes Zeichen.")
    os.makedirs(os.path.dirname(ENV_FILE), exist_ok=True)
    fd = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(f"export DOMAIN={env['DOMAIN']}\n")
        handle.write(f"export IP={env['IP']}\n")
        handle.write(f"export ADMIN_PASSWORD='{env['ADMIN_PASSWORD']}'\n")
        handle.write(
            "# NEVER CHANGE THE LDAP_DC VALUE AFTER THE INITIAL SETUP! "
            "SAMBA AD DC DOMAIN CANT BE CHANGED AFTER INITIAL SETUP!\n"
        )
        handle.write(f"export LDAP_DC={env['LDAP_DC']}\n")
        handle.write(f"export LANGUAGE_CODE={env['LANGUAGE_CODE']}\n")


def planned_steps(cfg: SetupConfig, domain: str) -> list:
    wanted = {"basics", "redis", "finish", "websuite"}
    if cfg.apps:
        wanted.add("samba_dc")
    if domain == LOCAL_DOMAIN:
        wanted.add("https")
    wanted.update(cfg.apps)
    if cfg.office:
        wanted.add(cfg.office)
    return [step for step, _ in STEP_MARKERS if step in wanted]


def start(cfg: SetupConfig, password: str) -> dict:
    """Write the env file and launch install.sh once. Raises SetupError."""
    message = password_error(password)
    if message:
        raise SetupError("validation_failed", fields={"password": "password_invalid"}, detail=message)

    os.makedirs(STATE_DIR, exist_ok=True)
    if os.path.exists(FLAG_FILE):
        raise SetupError("already_started")
    try:
        # The lock: whoever creates the run file first is the only one to start.
        lock = os.open(RUN_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SetupError("already_started")

    ip = server_ip()
    env = install_env(cfg, password, ip)
    steps = planned_steps(cfg, env["DOMAIN"])
    run = {
        "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "config": cfg.as_dict(),
        "domain": env["DOMAIN"],
        "custom_access": env["CUSTOM_ACCESS"],
        "websuite_host": env["WEBSUITE_HOST"],
        "ip": ip,
        "steps": steps,
        "dry_run": is_dry_run(),
        "pid": None,
    }

    try:
        if not is_dry_run():
            write_env_file(env)
        script = DRY_RUN_SCRIPT if is_dry_run() else INSTALL_SCRIPT
        if not os.path.isfile(script):
            raise SetupError("installer_missing", detail=script)

        cwd = GENERAL_DIR if os.path.isdir(GENERAL_DIR) else os.path.dirname(script)
        open(LOG_FILE, "w", encoding="utf-8").close()
        if not is_dry_run() and shutil.which("systemd-run"):
            _start_unit(script, cwd, env)
            run["unit"] = SYSTEMD_UNIT
        else:
            # Test mode and machines without systemd: a plain child process.
            process_env = dict(os.environ)
            process_env.update(env)
            log = open(LOG_FILE, "a", encoding="utf-8")
            process = subprocess.Popen(
                ["/usr/bin/bash", script],
                cwd=cwd,
                env=process_env,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            log.close()
            run["pid"] = process.pid
    except Exception:
        os.close(lock)
        os.remove(RUN_FILE)
        raise

    with os.fdopen(lock, "w") as handle:
        json.dump(run, handle)
    # The code has done its job; the session that started keeps its flag.
    forget_code()
    return run


def _start_unit(script: str, cwd: str, env: dict):
    """Run `script` as the transient unit websuite-setup.

    The environment (with the admin password) goes through a root-only file the
    run deletes on its first line, never through the systemd-run command line,
    which any user could read in the process list or the unit's properties.
    """
    fd = os.open(RUN_ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        for key, value in env.items():
            handle.write(f"export {key}={shlex.quote(str(value))}\n")
    command = (
        f"set -a; . {shlex.quote(RUN_ENV_FILE)}; set +a; rm -f {shlex.quote(RUN_ENV_FILE)}; "
        f"exec /usr/bin/bash {shlex.quote(script)}"
    )
    subprocess.run(
        [
            "systemd-run",
            f"--unit={SYSTEMD_UNIT}",
            "--collect",
            "--quiet",
            f"--property=WorkingDirectory={cwd}",
            f"--property=StandardOutput=append:{LOG_FILE}",
            f"--property=StandardError=append:{LOG_FILE}",
            "/usr/bin/bash",
            "-c",
            command,
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )


def _unit_active(unit: str) -> bool:
    """Only a clear answer from systemd ends the run.

    Under the load of the installation `systemctl` can time out or fail for a
    moment (package scripts reload systemd); reporting that as a failed setup
    would be a false alarm. A finished transient unit is collected and then
    shows up as "inactive".
    """
    try:
        result = subprocess.run(
            ["systemctl", "show", "--property=ActiveState", "--value", unit],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    state = result.stdout.strip()
    if result.returncode != 0 or not state:
        return True
    return state not in ("inactive", "failed")


def _running(run: dict) -> bool:
    if run.get("unit"):
        return _unit_active(run["unit"])
    return _alive(run.get("pid"))


def reset_dry_run():
    """Development only: allow another simulated run."""
    for path in (RUN_FILE, LOG_FILE):
        try:
            os.remove(path)
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# Progress
# --------------------------------------------------------------------------- #


def _alive(pid) -> bool:
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False
    # A finished child that nobody reaped is a zombie, not a running install.
    try:
        with open(f"/proc/{int(pid)}/stat", "r", encoding="utf-8") as handle:
            return handle.read().split(")")[-1].split()[0] != "Z"
    except OSError:
        return True


def _read_log() -> str:
    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def access_info(run: dict) -> dict:
    cfg = run.get("config", {})
    domain = run.get("domain", "")
    ip = run.get("ip", "")
    custom = run.get("custom_access", "")

    # The WebSuite is what people should open; the old portal stays as a fallback.
    if custom:
        classic = f"https://{ip}:{LITE_PORT}" if custom == f":{LITE_PORT}" else f"https://{custom}"
        host = ip if custom == f":{LITE_PORT}" else custom.split(":")[0]
        portal = f"https://{host}:{WEBSUITE_PORT}"
    else:
        classic = f"https://portal.{domain}"
        portal = f"https://websuite.{domain}"
    if run.get("websuite_host"):
        portal = f"https://{run['websuite_host']}"

    apps = []
    catalog = {entry["id"]: entry for entry in app_catalog()}
    for app in list(cfg.get("apps", [])) + ([cfg["office"]] if cfg.get("office") else []):
        subs = catalog.get(app, {}).get("subdomains") or []
        if subs and not custom:
            apps.append({"id": app, "url": f"https://{subs[-1]}.{domain}"})

    info = {"portal_url": portal, "classic_url": classic, "username": "Administrator", "apps": apps, "local": domain == LOCAL_DOMAIN, "ip": ip}
    if domain == LOCAL_DOMAIN and not custom:
        names = [domain] + [f"{s}.{domain}" for s in SUBDOMAINS + ["cert", "websuite"]]
        info["etc_hosts"] = f"{ip} " + " ".join(names)
        info["cert_url"] = f"https://cert.{domain}/lan.crt"
    return info


def progress(include_log: bool) -> dict:
    run = read_run()
    if run is None:
        return {"status": "running" if os.path.exists(FLAG_FILE) else "idle", "steps": []}

    log = _read_log()
    seen = {}
    for step, marker in STEP_MARKERS:
        index = log.find(marker)
        if index >= 0:
            seen[step] = index

    planned = run.get("steps", [])
    current = None
    for step in planned:
        if step in seen and (current is None or seen[step] >= seen[current]):
            current = step

    finished = END_MARKER in log
    alive = _running(run)
    if finished:
        status = "done"
    elif alive:
        status = "running"
    else:
        status = "failed"

    # Everything before the current step is done (a step install.sh skipped by
    # its own conditions counts as passed), everything after it is pending. A
    # run that died before its first marker failed on the first step.
    if current is None and status == "failed" and planned:
        current = planned[0]
    position = planned.index(current) if current in planned else -1
    steps = []
    warnings = set(STEP_FAILED.findall(log))
    for index, step in enumerate(planned):
        if finished or index < position:
            state = "warning" if step in warnings else "done"
        elif index == position:
            state = "running" if status == "running" else "failed"
        else:
            state = "pending"
        steps.append({"id": step, "state": state})

    started = run.get("started_at")
    elapsed = 0
    if started:
        try:
            delta = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(started)
            elapsed = max(0, int(delta.total_seconds()))
        except ValueError:
            pass

    payload = {
        "status": status,
        "steps": steps,
        "current": current,
        "elapsed": elapsed,
        "rebooting": REBOOT_MARKER in log,
        "warnings": [step for step in planned if step in warnings],
        "config": run.get("config", {}),
        "access": access_info(run),
        "dry_run": bool(run.get("dry_run")),
    }
    if include_log:
        payload["log_tail"] = "\n".join(log.splitlines()[-LOG_TAIL_LINES:])
    return payload


# --------------------------------------------------------------------------- #
# DNS check
# --------------------------------------------------------------------------- #


# Asked instead of the local resolver: the server's own cache (or Samba's DNS)
# would not see records the user just created at their provider. Quad9 is what
# Libre Workspace uses anyway.
PUBLIC_RESOLVERS = ["9.9.9.9", "149.112.112.112"]
# myip.opendns.com answers with the address the question came from -- the
# public IPv4 behind any NAT, without an extra HTTP service.
OPENDNS_RESOLVERS = ["208.67.222.222", "208.67.220.220"]
DNS_TIMEOUT = 3.0
PUBLIC_IP_TTL = 300

_public_ip_cache: dict = {}


def _resolver(nameservers):
    """dnspython resolver for the given servers, or None when it is not installed."""
    try:
        import dns.resolver
    except ImportError:
        return None
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = list(nameservers)
    resolver.lifetime = DNS_TIMEOUT
    resolver.timeout = DNS_TIMEOUT
    return resolver


def _lookup(host: str, rtype: str) -> list:
    """Answers for one record, [] when there is none. MX gives the target host."""
    resolver = _resolver(PUBLIC_RESOLVERS)
    if resolver is None:
        # Fallback without dnspython: the system resolver, A/AAAA only.
        if rtype == "MX":
            return []
        family = socket.AF_INET if rtype == "A" else socket.AF_INET6
        try:
            return sorted({i[4][0] for i in socket.getaddrinfo(host, None, family, proto=socket.IPPROTO_TCP)})
        except OSError:
            return []
    try:
        answer = resolver.resolve(host, rtype)
    except Exception:  # NXDOMAIN, NoAnswer, timeout -- all mean "not there (yet)"
        return []
    if rtype == "MX":
        return sorted(str(r.exchange).rstrip(".").lower() for r in answer)
    return sorted({r.to_text() for r in answer})


def public_ipv4() -> str:
    cached = _public_ip_cache.get("v4")
    now = datetime.datetime.now().timestamp()
    if cached and now - cached[1] < PUBLIC_IP_TTL:
        return cached[0]
    ip = ""
    resolver = _resolver(OPENDNS_RESOLVERS)
    if resolver is not None:
        try:
            ip = resolver.resolve("myip.opendns.com", "A")[0].to_text()
        except Exception:
            ip = ""
    _public_ip_cache["v4"] = (ip, now)
    return ip


def public_ipv6() -> str:
    """The server's first global IPv6 address, if it has one (no NAT for IPv6)."""
    try:
        out = subprocess.run(
            ["ip", "-6", "-o", "addr", "show", "scope", "global"], capture_output=True, text=True, timeout=5
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    for match in re.finditer(r"inet6\s+([0-9a-f:]+)/\d+", out):
        try:
            address = ipaddress.ip_address(match.group(1))
        except ValueError:
            continue
        if address.is_global:
            return str(address)
    return ""


def dns_status(domain: str, wildcard: bool, mail: bool) -> dict:
    """What has to be set at the DNS provider, and what is set already.

    Each record is ok (points here), wrong (points elsewhere) or missing.
    """
    ipv4, ipv6 = public_ipv4(), public_ipv6()
    # A random label proves the wildcard record without guessing app names.
    probe = f"ws-{secrets.token_hex(3)}.{domain}"

    wanted = []  # (name at the provider, queried host, type, expected)
    if ipv4:
        wanted.append(("@", domain, "A", ipv4))
        if wildcard:
            wanted.append(("*", probe, "A", ipv4))
    if ipv6:
        wanted.append(("@", domain, "AAAA", ipv6))
        if wildcard:
            wanted.append(("*", probe, "AAAA", ipv6))
    if mail:
        wanted.append(("@", domain, "MX", domain))

    records = []
    for host_name, host, rtype, expected in wanted:
        name = domain if host_name == "@" else f"{host_name}.{domain}"
        found = _lookup(host, rtype)
        if rtype == "MX":
            # Fine if any mail exchanger ends up at this server.
            ok = expected in found or any(ipv4 and ipv4 in _lookup(mx, "A") for mx in found)
        else:
            ok = expected in found
        state = "ok" if ok else ("wrong" if found else "missing")
        record = {"host": host_name, "name": name, "type": rtype, "expected": expected, "found": found, "state": state}
        if rtype == "MX":
            record["priority"] = 10
        records.append(record)
    return {"ipv4": ipv4, "ipv6": ipv6, "records": records}
