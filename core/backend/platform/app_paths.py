"""
Ein Pfad dieser App (`/crm/leads/1`) - die eine Pruefung im Server, wie `appPath()` im Browser
(`core/frontend/design/safeHref.ts`).

Nicht nur "beginnt mit `/`, nicht mit `//`": Browser machen aus `/\\andere.seite`, `/\\t/andere.seite`
oder `/\\n/andere.seite` eine fremde Adresse. Darum ohne Backslash und ohne Steuerzeichen.
"""

import re

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def is_app_path(value, limit: int = 2000) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= limit
        and value.startswith("/")
        and not value.startswith("//")
        and "\\" not in value
        and not _CONTROL.search(value)
    )
