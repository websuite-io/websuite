"""
`manage.py reife_daten` - was die Registry ueber die Module weiss, als JSON fuer die Reife-Pruefung
(`npm run reife`, `core/tools/reife.mjs`, Core 1.3.8).

Der Core nennt dabei kein Modul: er gibt aus, was sich angemeldet hat - Router mit ihren Endpunkten,
Tabellen, Beitraege zur Sicherung, Demo-Daten, Suche, Importe - und die Eintraege des
Sicherheitsvertrags (Core und Produkt). Bewerten tut `reife.mjs`.
"""

import importlib.util
import json

from django.core.management.base import BaseCommand


def owner(module: str) -> str:
    """`crm.anrufe` -> `crm`: eine Erweiterung zaehlt zu ihrem Modul."""
    return str(module or "core").split(".", 1)[0]


def endpoints():
    from core.backend.registry import ROUTERS

    out = []
    for entry in ROUTERS:
        for path, view in entry.router.path_operations.items():
            for operation in view.operations:
                for method in operation.methods:
                    out.append({"module": entry.module, "method": method,
                                "path": ("/api" + entry.prefix + path).replace("//", "/"),
                                "public": entry.public, "session_only": entry.session_only})
    return out


def contract():
    """ANONYMOUS und TEAM von Core und Produkt - Pfade, nicht Gruende."""
    from django.conf import settings

    from core.backend.registry.activation import REPO_ROOT

    keys: dict[str, list] = {"anonymous": [], "team": []}
    sources = [REPO_ROOT / "core" / "backend" / "platform" / "test_security_contract.py",
               REPO_ROOT / "products" / settings.PRODUCT.name / "security_contract.py"]
    for index, path in enumerate(sources):
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location(f"reife_vertrag_{index}", path)
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception:  # noqa: BLE001 - ohne pytest fehlt nur der Teil des Core
            continue
        for name, key in (("ANONYMOUS", "anonymous"), ("TEAM", "team")):
            keys[key] += [list(k) for k in getattr(module, name, {})]
    return keys


def server_i18n() -> dict[str, int]:
    """Modul -> Zahl der `tr("…")` ohne Englisch (`i18n/scan.py`, wie die Tests der Module)."""
    from core.backend.i18n.scan import problems
    from core.backend.registry.activation import REPO_ROOT

    out = {}
    modules = REPO_ROOT / "modules"
    # Ohne `modules/` (die Kopie des Core) gibt es nichts zu zaehlen.
    for folder in sorted(modules.iterdir()) if modules.is_dir() else []:
        if (folder / "module.json").is_file():
            out[folder.name] = len([p for p in problems(folder) if "/server/" not in p])
    return out


def collect() -> dict:
    from core.backend import registry

    backups = []
    for contribution in registry.BACKUPS:
        try:
            tables = list(contribution.tables())
        except Exception:  # noqa: BLE001
            tables = []
        backups.append({"module": getattr(contribution, "module", "core"), "tables": tables})
    return {
        "endpoints": endpoints(),
        "tables": [{"name": name, "module": module} for name, module in sorted(registry.TABLE_OWNERS.items())],
        "backups": backups,
        "demo": sorted(registry.DEMO_DATA),
        "search": sorted(p.module for p in registry.SEARCH_PROVIDERS.values()),
        "imports": sorted({getattr(t, "module", "") for t in registry.IMPORTS.values()}),
        "load_checks": sorted({c.module for c in getattr(registry, "LOAD_CHECKS", [])}),
        "contract": contract(),
        "server_i18n": server_i18n(),
    }


class Command(BaseCommand):
    help = "Was die Registry ueber die Module weiss, als JSON (fuer npm run reife)."

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(collect(), ensure_ascii=False))
