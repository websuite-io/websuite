# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("Module aus eigenen Repositories", 1100, 560,
            "Jedes Modul hat sein Repository und seine Versionen. Ein Produkt nennt, welche es nutzt.")

d.group("fj", 40, 80, 440, 400, "Forgejo — websuite-io/")
d.box("k", 70, 120, 380, 60, "modulstack (Kern)", ["Tags v1.0.1, v1.0.2 …"], "planned")
d.box("s", 70, 196, 380, 60, "modulstack-scripts-modul", ["Tags v0.8.1 … + Paket"], "planned")
d.box("c", 70, 272, 380, 60, "modulstack-crm-modul", ["Tags v0.1.1 … v0.5.1 + Paket"], "planned")
d.box("d", 70, 348, 380, 60, "modulstack-dashboard-modul", ["Tags v0.1.0 … + Paket"], "planned")

d.box("p", 640, 120, 420, 116, "modulstack-workspace-app (Open Source)", [
    "product.json: crm 0.1.1, dashboard 0.1.0 …",
    "npm run module:sync — holt genau diese Tags",
    "npm run module:outdated — zeigt neuere"], "planned")
d.box("app", 640, 270, 420, 100, "Laufende App", [
    "Einstellungen → Module:",
    "„CRM: Update verfügbar 0.5.1“",
    "Aktualisieren behält die Daten"], "planned")

d.box("m", 640, 400, 420, 86, "websuite (Marke, privat)", [
    "Name, Logo, Farbe, Store, Update-Kanal",
    "über der offenen Ausgabe"], "planned")
d.edge("k", "p", "Versionen holen", src_side="r", dst_side="l")
d.edge("app", "m", "", dashed=True)
d.edge("c", "app", "neue Version erkannt", src_side="r", dst_side="l", dashed=True)
d.edge("p", "app", "")

d.legende(40, 530, waagerecht=True)
d.write(os.path.join(HIER, "..", "5-repositories.drawio.svg"))
