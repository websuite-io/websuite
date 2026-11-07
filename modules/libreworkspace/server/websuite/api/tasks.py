"""Shared view of the server's task queue.

The queue is a directory, not a table: /var/lib/libre-workspace/tasks holds
Queued, Running and Completed, and a task's status is the folder it sits in.
unix.get_all_tasks() and unix.get_task_details() already read that; this module
only translates their output into the shape the SPA wants and answers the one
question upstream cannot: which app does a task belong to.

Upstream's add_task() returns nothing, so a caller cannot learn the filename it
just created -- snapshot() before the action and new_since() after it recover
the same information from the directory, under action_lock() so two workers
cannot mix up their tasks.
"""

import contextlib
import fcntl
import os
import re

TASKS_DIR = "/var/lib/libre-workspace/tasks"
ACTIVE_DIRS = ("Queued", "Running")
ALL_DIRS = ("Queued", "Running", "Completed")

# task_2026_09_05_221530_0007_tmpab12cd_setup_nextcloud.sh
TASK_FILENAME = re.compile(r"^task_\d{4}_\d{2}_\d{2}_\d{6}_\d{4}_[\w.-]+\.sh$")

STATUS = {"Queued": "queued", "Running": "running", "Completed": "completed"}

# How queue_module_action and addon_center name the scripts they queue. The
# temp-file prefix in front of them is stripped by upstream's display name.
# "lwaction_{id}_" is ours: queue.queue_action names a module's own settings
# action that way, so it counts towards the app being busy like any install.
APP_SCRIPTS = (
    "setup_{id}",
    "remove_{id}",
    "rebuild_{id}",
    "update_{id}",
    "install_addon_{id}",
    "uninstall_addon_{id}",
    "update_addon_{id}",
    "lwaction_{id}_",
)

LOCK_NAME = ".websuite_actions.lock"


@contextlib.contextmanager
def action_lock():
    """Serialise "is the app busy? then queue" across gunicorn workers.

    Without it two administrators clicking at the same moment both pass the busy
    check and both queue, and the before/after comparison can hand each of them
    the other one's task. A missing or unwritable queue directory (development)
    degrades to no lock rather than to no action.
    """
    handle = None
    try:
        handle = open(os.path.join(TASKS_DIR, LOCK_NAME), "a")
        fcntl.flock(handle, fcntl.LOCK_EX)
    except OSError:
        if handle:
            handle.close()
        handle = None
    try:
        yield
    finally:
        if handle:
            fcntl.flock(handle, fcntl.LOCK_UN)
            handle.close()


def is_valid_filename(name: str) -> bool:
    """Guard before a name is ever joined onto a path."""
    return bool(name) and "/" not in name and bool(TASK_FILENAME.match(name))


def _names_in(folders) -> set:
    seen = set()
    for folder in folders:
        try:
            seen.update(os.listdir(os.path.join(TASKS_DIR, folder)))
        except OSError:
            continue
    return seen


def active_names() -> set:
    """Names of everything currently queued or running."""
    return _names_in(ACTIVE_DIRS)


def snapshot() -> set:
    """Names across all three folders, as the baseline for new_since().

    Completed has to be part of it: a task that finished earlier would
    otherwise look new the next time, and the caller would follow the wrong
    one.
    """
    return _names_in(ALL_DIRS)


def new_since(before: set) -> list:
    """Task files that appeared since the snapshot, oldest first.

    Completed is included as well: a very short script can be through the whole
    queue before the response is written.
    """
    found = []
    for folder in ALL_DIRS:
        try:
            names = os.listdir(os.path.join(TASKS_DIR, folder))
        except OSError:
            continue
        found.extend(n for n in names if n.endswith(".sh") and n not in before)
    return sorted(found)


def app_id_of(task_name: str, app_ids) -> str | None:
    """The app a task belongs to, or None for backups, updates and the like.

    Matched against the script names the install paths generate. The longest id
    wins, so "nextcloud" is not mistaken for a prefix of another app.
    """
    for app_id in sorted(app_ids, key=len, reverse=True):
        for pattern in APP_SCRIPTS:
            if pattern.format(id=app_id) in task_name:
                return app_id
    return None


def busy_app_ids(app_ids) -> set:
    """Apps with a queued or running task -- their buttons must stay disabled."""
    busy = set()
    for name in active_names():
        app_id = app_id_of(name, app_ids)
        if app_id:
            busy.add(app_id)
    return busy


# queue_module_action wraps every action in a tempfile, so the raw name reads
# "tmp_6bg1bou_setup_nextcloud". Upstream strips that with ^tmp[a-z0-9]+_, which
# fails whenever mkstemp's random part starts with an underscore -- the old
# portal then shows "Tmp 6Bg1Bou Setup Nextcloud". Anything between "tmp" and
# the action word is dropped here instead, so the length and the alphabet of
# that random part stop mattering.
TEMP_PREFIX = re.compile(r"^tmp[a-z0-9_]*?_(?=[a-z]+_)", re.IGNORECASE)
# add_task prepends task_<date>_<time>_<counter>_ to whatever it queues. Callers
# hand us either that full file name or just the script part, so both are peeled.
QUEUE_PREFIX = re.compile(r"^task_\d{4}_\d{2}_\d{2}_\d{6}_\d{4}_")


def display_name_of(task_name: str, app_id: str | None = None) -> str:
    """A readable name for a queued script, e.g. "Setup Nextcloud".

    A module's own action is named lwaction_<app>_<action>, and both parts may
    contain underscores ("samba_dc" and "set_domain"), so the split is only
    unambiguous once the app is known -- which is why app_id is passed in from
    to_summary rather than guessed from the file name.
    """
    name = QUEUE_PREFIX.sub("", task_name or "")
    if name.endswith(".sh"):
        name = name[:-3]
    name = TEMP_PREFIX.sub("", name)

    prefix = f"lwaction_{app_id}_" if app_id else None
    if prefix and name.startswith(prefix):
        action = name[len(prefix) :]
        return f"{app_id.replace('_', ' ').title()}: {action.replace('_', ' ').title()}"
    return name.replace("_", " ").title()


def created_at_of(filename: str) -> str | None:
    """The timestamp the queue file name carries, as 'YYYY-MM-DD HH:MM:SS'.

    Used for a task that was just queued: get_all_tasks() parses this too, but
    the action endpoint answers before it has run.
    """
    match = re.match(r"^task_(\d{4})_(\d{2})_(\d{2})_(\d{2})(\d{2})(\d{2})_", filename or "")
    if not match:
        return None
    year, month, day, hour, minute, second = match.groups()
    return f"{year}-{month}-{day} {hour}:{minute}:{second}"


def to_summary(raw: dict, app_ids=()) -> dict:
    """One entry of unix.get_all_tasks(), without the presentation of the old portal.

    The hex colours upstream attaches are dropped; the SPA styles by status.
    """
    app_id = app_id_of(raw.get("name") or "", app_ids)
    filename = raw.get("filename")
    return {
        "id": filename,
        "name": display_name_of(raw.get("name") or "", app_id) or raw.get("display_name") or "",
        "status": STATUS.get(raw.get("status"), "queued"),
        "success": raw.get("success"),
        "created_at": raw.get("created_at_str") or created_at_of(filename or ""),
        # 'app' for anything the portal triggered, 'system' for backups,
        # updates, patches and the signal scripts that follow an install.
        "kind": "app" if app_id else "system",
        "app_id": app_id,
    }


def last_results(app_ids) -> dict:
    """Outcome of each app's most recent finished task: {app_id: {...}}.

    The first line of a Completed file is the exit code (unix.process_task_queue).
    File names start with date, time and a counter, so sorting them is
    chronological. Lets the store show an install that failed instead of
    trusting /root/<id> alone.
    """
    folder = os.path.join(TASKS_DIR, "Completed")
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".sh"))
    except OSError:
        return {}
    results = {}
    for name in names:
        app_id = app_id_of(name, app_ids)
        if not app_id:
            continue
        try:
            with open(os.path.join(folder, name), "r", errors="replace") as handle:
                exit_code = int(handle.readline().strip())
        except (OSError, ValueError):
            continue
        results[app_id] = {"filename": name, "exit_code": exit_code, "success": exit_code == 0}
    return results
