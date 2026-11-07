"""Die Tests der Erweiterung.

Sie laufen auch auf Rechnern ohne eingerichtetes Libre Workspace. Damit die
Prüfung „läuft die Warteschlange?“ (`queue_health`) dort nicht jede Aktion
abweist, gilt sie in der Testsuite als laufend. Wer die Prüfung selbst testet,
setzt `REAL_STATE` wieder ein (`test_queue_health.py`).
"""

from unittest.mock import patch

from websuite.api import queue_health

REAL_STATE = queue_health.state
patch.object(queue_health, "state", lambda: {"runs": True, "reason": None}).start()
