"""Cancelling a task in the server's queue.

Upstream's queue (unix.process_task_queue) runs one script after the other with
Popen, keeps no PID and knows no cancel, so a hanging script blocks every task
behind it. Nothing here changes upstream:

- A queued task is taken out of Queued/ with one rename -- atomic against the
  queue's own rename into Running/ -- and written to Completed/ in upstream's
  format with exit code 130.
- A running task is found by its command line (/usr/bin/bash <Running/file>)
  and its process tree is terminated from the leaves up. Only the tree, never
  the process group: the bash shares its group with the queue runner, which
  would die with it. The queue then records the non-zero exit code itself and
  takes the next task.

Which tasks were cancelled, and by whom, is kept as a marker file per task in
CANCELLED_DIR. The log cannot carry it: upstream writes the running log through
its own file offset, so a line appended from here could be overwritten.
"""

import os
import signal
import time
from datetime import datetime

from . import tasks as task_utils

CANCELLED_DIR_NAME = ".websuite_cancelled"
# What the shell uses for "terminated by Ctrl-C"; for a queued task that never ran.
EXIT_CANCELLED = 130
TERM_GRACE_SECONDS = 10
PROC = "/proc"


class NotFound(Exception):
    pass


class AlreadyFinished(Exception):
    pass


class ProcessNotFound(Exception):
    """In Running/, but no matching bash: just starting, or just finishing."""


def _cancelled_dir() -> str:
    return os.path.join(task_utils.TASKS_DIR, CANCELLED_DIR_NAME)


def cancelled_names() -> set:
    """Every task that was cancelled through the WebSuite."""
    try:
        return set(os.listdir(_cancelled_dir()))
    except OSError:
        return set()


def cancelled_by(filename: str) -> str | None:
    """Who cancelled this task, or None if it was not cancelled."""
    try:
        with open(os.path.join(_cancelled_dir(), filename), "r", errors="replace") as handle:
            return handle.read().strip() or "?"
    except OSError:
        return None


def _mark(filename: str, username: str) -> None:
    os.makedirs(_cancelled_dir(), exist_ok=True)
    with open(os.path.join(_cancelled_dir(), filename), "w") as handle:
        handle.write(username)


def _path(folder: str, filename: str) -> str:
    return os.path.join(task_utils.TASKS_DIR, folder, filename)


def _cancel_queued(filename: str, username: str) -> bool:
    """Take a task out of Queued/. False if the queue was faster and started it."""
    taken = _path("Queued", filename) + ".cancelling"
    try:
        os.rename(_path("Queued", filename), taken)
    except FileNotFoundError:
        return False

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # Same layout as process_task_queue writes, without the script: it carries
    # the environment, ADMIN_PASSWORD included, and nobody reads it from here.
    with open(_path("Completed", filename), "w") as handle:
        handle.write(f"{EXIT_CANCELLED}\n{now}\n0.00\n{now}\n")
        handle.write("Task was cancelled before it started.\n")
    os.chmod(_path("Completed", filename), 0o600)
    _mark(filename, username)
    os.remove(taken)
    return True


def _cmdline(pid: str) -> list:
    try:
        with open(os.path.join(PROC, pid, "cmdline"), "rb") as handle:
            raw = handle.read()
    except OSError:
        return []
    return [part.decode(errors="replace") for part in raw.split(b"\0") if part]


def runs_script(args: list, script: str) -> bool:
    """Is this command line a bash running exactly this script?

    Usually ["/usr/bin/bash", script]. Under binary emulation (an amd64 machine
    on an ARM host) the interpreter path appears twice in front of it:
    ["/usr/bin/bash", "/usr/bin/bash", script]. So the script may come at any
    position, as long as a bash comes before it.
    """
    if script not in args[1:]:
        return False
    position = args.index(script)
    return any(os.path.basename(arg) == "bash" for arg in args[:position])


def find_task_pid(filename: str) -> int | None:
    """The bash process the queue started for this task."""
    script = _path("Running", filename)
    try:
        pids = sorted((p for p in os.listdir(PROC) if p.isdigit()), key=int)
    except OSError:
        return None
    for pid in pids:
        if runs_script(_cmdline(pid), script):
            return int(pid)
    return None


def _children(pid: int) -> list:
    found = []
    try:
        threads = os.listdir(os.path.join(PROC, str(pid), "task"))
    except OSError:
        return found
    for tid in threads:
        try:
            with open(os.path.join(PROC, str(pid), "task", tid, "children")) as handle:
                found.extend(int(c) for c in handle.read().split())
        except (OSError, ValueError):
            continue
    return found


def process_tree(pid: int) -> list:
    """The process and all its descendants, deepest first."""
    order = []

    def walk(current):
        for child in _children(current):
            walk(child)
        order.append(current)

    walk(pid)
    return order


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # A zombie is dead for our purposes; its parent reaps it.
    try:
        with open(os.path.join(PROC, str(pid), "stat")) as handle:
            return handle.read().split(")")[-1].split()[0] != "Z"
    except (OSError, IndexError):
        return False


def _signal_all(pids, sig) -> None:
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            continue


def terminate_tree(pid: int, grace: float = TERM_GRACE_SECONDS) -> None:
    """SIGTERM from the leaves up, SIGKILL for whatever is left after the grace period."""
    tree = process_tree(pid)
    _signal_all(tree, signal.SIGTERM)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if not any(_alive(p) for p in tree):
            return
        time.sleep(0.2)
    # Children started during the grace period count too.
    _signal_all([p for p in process_tree(pid) + tree if _alive(p)], signal.SIGKILL)


def cancel(filename: str, username: str) -> str:
    """Cancel a queued or running task. Returns the status it had: 'queued' or 'running'.

    Raises NotFound for an unknown task, AlreadyFinished for a completed one and
    ProcessNotFound when the task sits in Running/ without a process to stop.
    """
    with task_utils.action_lock():
        if os.path.isfile(_path("Queued", filename)):
            if _cancel_queued(filename, username):
                return "queued"
        if os.path.isfile(_path("Completed", filename)):
            raise AlreadyFinished(filename)
        if not os.path.isfile(_path("Running", filename)):
            raise NotFound(filename)
        pid = find_task_pid(filename)
        if pid is None:
            # Between the rename into Running/ and the Popen, or already done.
            raise ProcessNotFound(filename)
        _mark(filename, username)

    # Outside the lock: waiting for the processes must not block other actions.
    terminate_tree(pid)
    return "running"
