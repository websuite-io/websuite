"""
Was auf diesem Server läuft - für die Info-Seite in den Einstellungen.

Core, Produkt, jedes Modul mit Version, verlangter Core-Version und Abhängigkeiten,
dazu die Erweiterungen, die im Ordner eines Moduls liegen. Alles aus dem, was
`activation.py` beim Start ohnehin gelesen und geprüft hat (`settings.PRODUCT`) -
die Seite zeigt also genau das, was wirklich geladen ist, nicht was irgendwo steht.
"""

import platform
import shutil
import subprocess
import sys

import django
from django.conf import settings
from ninja import Router
from ninja.security import django_auth

from core.backend import native
from core.backend.platform.update_state import installed_release
from core.backend.registry.activation import core_homepage, core_version, untested
from core.backend.registry.state import listed_extensions

router = Router(auth=django_auth)


def node_version() -> str | None:
    """
    Node.js auf diesem Server - bei jedem Aufruf gefragt (`node --version`), also auch nach einem
    Update von Hand richtig. `None`, wenn es kein Node im Pfad des Dienstes gibt.
    """
    node = shutil.which("node")
    if not node:
        return None
    try:
        out = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=3, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return out.strip().removeprefix("v") or None


@router.get("")
def info(request):
    product = settings.PRODUCT
    return {
        # `version` fuer Vergleiche (`requires_core`), `release` zum Anzeigen: mit Stufe (beta.18).
        "core": {"version": core_version(), "release": installed_release(), "homepage": core_homepage()},
        # Leer in der Entwicklung, sonst der Kanal der installierten Version.
        "channel": settings.CHANNEL,
        "product": {"name": product.name, "label": product.label or product.name,
                    "version": product.version, "stage": product.stage, "homepage": product.homepage},
        "modules": [
            {
                "name": spec.name,
                "label": spec.label or spec.name,
                "label_en": spec.label_en,
                "version": spec.version,
                "requires_core": spec.requires_core,
                "kind": spec.kind,
                "stage": spec.stage,
                "tested_core": spec.tested_core,
                # Laeuft ein neuerer Core, als das Modul getestet wurde? (Einzel-Updates, Core 1.3.2)
                "untested": untested(core_version(), spec.tested_core),
                "depends_on": list(spec.depends_on),
                "extensions": listed_extensions(spec.name),
            }
            for spec in product.modules
        ],
        "runtime": {
            "python": platform.python_version(),
            "django": django.get_version(),
            "node": node_version(),
            "database": settings.DATABASES["default"]["ENGINE"].rsplit(".", 1)[-1],
            # Im Container: die Vorsilbe seiner Einstellungen (`WEBSUITE`), sonst leer.
            "container": settings.CONTAINER,
            # Der Rust-Teil des Core (`core/native/`): da, abgeschaltet, Fassung.
            "native": native.status(),
        },
    }
