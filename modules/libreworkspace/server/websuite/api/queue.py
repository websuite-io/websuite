"""Putting a module's own script into the server's task queue.

unix.queue_module_action() would almost do, but it names the queued file after
the script, and add_task() derives the task name from that -- so a plugin action
called restart.sh would end up indistinguishable from any other restart and
tasks.app_id_of() could not tell which app it belongs to. The wrapper below
carries "lwaction_<app>_<action>" in its name instead, which is what makes the
task show up as busy for that app and readable in the task centre.

Same execution model as an installation: the file lands in Queued/, the
libre-workspace service picks it up as root, the log ends up in Completed/.
Nothing runs inside the request.
"""

import os
import shlex
import tempfile

from . import tasks as task_utils

VENV_PYTHON = "/var/lib/libre-workspace/portal/venv/bin/python"
MANAGE_PY = "/usr/lib/libre-workspace/portal/manage.py"


def _wrapper(script_abs: str, cwd: str, signal: str | None) -> str:
    """The bash the queue will run. Every path goes through shlex.quote.

    The signal only fires on success, exactly as queue_module_action does it:
    a failed action must not tell the rest of the system it finished.
    """
    lines = [
        "#!/bin/bash",
        f"cd {shlex.quote(cwd)} || exit 1",
        f"/usr/bin/bash {shlex.quote(script_abs)}",
        "EXIT_CODE=$?",
    ]

    if signal:
        lines += _signal_lines(signal)

    lines.append("exit $EXIT_CODE")
    return "\n".join(lines) + "\n"


def _queue_script(name_suffix: str, content: str, env: dict) -> str | None:
    """Write `content` to a temp file named ...<name_suffix>.sh and queue it.

    The suffix is what add_task() turns into the task name, so it decides which
    app the task is attributed to (tasks.APP_SCRIPTS). Returns the queue file
    name, or None if it vanished.
    """
    import unix.unix_scripts.unix as unix

    before = task_utils.snapshot()

    handle, tmp = tempfile.mkstemp(suffix=f"_{name_suffix}.sh")
    try:
        with os.fdopen(handle, "w") as out:
            out.write(content)
        unix.add_task(tmp, env)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass

    # Without this the service would only notice at its next full minute.
    unix.trigger_cron_service()

    queued = task_utils.new_since(before)
    return queued[0] if queued else None


def queue_action(app_id: str, action_id: str, script_abs: str, cwd: str, env: dict,
                 signal: str | None = None) -> str | None:
    """Queue one action and return the queue file name, or None if it vanished.

    Upstream's add_task() returns nothing, so the name is recovered by
    comparing the queue before and after -- the same trick views_apps uses for
    install and uninstall.
    """
    return _queue_script(f"lwaction_{app_id}_{action_id}", _wrapper(script_abs, cwd, signal), env)


def addon_package(app_id: str) -> str:
    return f"libre-workspace-module-{app_id}"


def _signal_lines(signal: str) -> list:
    code = f"from unix.unix_scripts.unix import trigger_signal; trigger_signal({signal!r})"
    quoted = shlex.quote(code)
    return [
        "if [ $EXIT_CODE -eq 0 ]; then",
        f"  if [ -x {shlex.quote(VENV_PYTHON)} ]; then",
        f"    {shlex.quote(VENV_PYTHON)} {shlex.quote(MANAGE_PY)} shell -c {quoted}",
        "  else",
        f"    python3 {shlex.quote(MANAGE_PY)} shell -c {quoted}",
        "  fi",
        "fi",
    ]


def update_script(app_id: str, module_root: str) -> str:
    """Upgrade the add-on package (if it is one), then run update_<id>.sh.

    upstream's addon_center.update_addon() only runs `apt update` and never
    upgrades the package itself; unix.update_module() does not touch apt at all.
    """
    package = shlex.quote(addon_package(app_id))
    script = shlex.quote(os.path.join(module_root, f"update_{app_id}.sh"))
    lines = [
        "#!/bin/bash",
        "(",
        "  set -e",
        f"  if dpkg -s {package} >/dev/null 2>&1; then",
        "    apt-get update",
        f"    DEBIAN_FRONTEND=noninteractive apt-get install -y --only-upgrade {package}",
        "  fi",
        f"  cd {shlex.quote(module_root)}",
        f"  /usr/bin/bash {script}",
        ")",
        "EXIT_CODE=$?",
    ]
    lines += _signal_lines(f"on_module_{app_id}_installed_or_updated.sh")
    lines.append("exit $EXIT_CODE")
    return "\n".join(lines) + "\n"


def queue_update(app_id: str, module_root: str, env: dict) -> str | None:
    return _queue_script(f"update_{app_id}", update_script(app_id, module_root), env)


def addon_removal_script(app_id: str) -> str:
    """Runs after remove_<id>.sh (the queue is serial) and drops the apt package."""
    package = shlex.quote(addon_package(app_id))
    return "\n".join([
        "#!/bin/bash",
        f"if dpkg -s {package} >/dev/null 2>&1; then",
        f"  DEBIAN_FRONTEND=noninteractive apt-get remove -y {package}",
        "fi",
    ]) + "\n"


def queue_addon_removal(app_id: str, env: dict) -> str | None:
    return _queue_script(f"uninstall_addon_{app_id}", addon_removal_script(app_id), env)


def base_env(app_id: str, action_id: str, module_root: str, instance_root: str | None) -> dict:
    """The environment every module script may rely on.

    Starts from the same variables setup_<id>.sh gets (DOMAIN, IP,
    ADMIN_PASSWORD, LDAP_DC) so a plugin action can do what the setup script
    does, and adds where the app's two directories are.
    """
    import unix.unix_scripts.unix as unix

    env = dict(unix.get_env_sh_variables())
    env["LW_APP_ID"] = app_id
    env["LW_ACTION"] = action_id
    env["LW_MODULE_DIR"] = module_root
    env["LW_INSTANCE_DIR"] = instance_root or ""
    return env
