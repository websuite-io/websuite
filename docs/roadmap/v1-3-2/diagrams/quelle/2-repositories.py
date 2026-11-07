# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("Zwei Repositories, zwei Versionen", 1160, 600,
            "WebSuite nutzt einen festen Core-Stand. Der Core bekommt nur eine neue Version, wenn es nötig ist.")

d.group("core", 40, 80, 400, 380, "websuite-io/modulstack — der Core (Vorlage)")
d.box("c13", 70, 120, 340, 60, "v1.3.0 — erschienen 22.10.2026", ["mit WebSuite-Teilen darin"], "core")
d.box("c14", 70, 200, 340, 76, "v1.3.2 — der erste reine Core", [
    "Produktschicht, Starter-Produkt",
    "WebSuite-Teile herausgelöst"], "planned")
d.box("c15", 70, 296, 340, 76, "v1.3.3 … — nur bei Bedarf", [
    "Sicherheit, neue Plätze, Allgemeines",
    "nicht für jede WebSuite-Funktion"], "planned")
d.box("starter", 70, 392, 340, 50, "products/starter — leeres Produkt zum Loslegen", [], "planned")

d.group("ws", 520, 80, 600, 380, "websuite-io/websuite — WebSuite")
d.box("lock", 550, 120, 540, 76, "Core-Dateien: genau Stand v1.3.2 (core.lock)", [
    "core/, src/, Werkzeuge — nicht von Hand ändern",
    "npm run core:check prüft das vor jedem Release"], "planned")
d.box("prodws", 550, 214, 260, 106, "products/websuite", [
    "version: 0.8.0",
    "core: >=1.3.2,<2",
    "Texte, Marke, Einrichtung"], "planned")
d.box("mods", 830, 214, 260, 106, "modules/", [
    "CRM, Tickets, Kampagnen …",
    "eigene Versionen",
    "Pakete im Store-Katalog"], "module")
d.box("tags", 550, 340, 540, 100, "Releases: v0.8.0-beta.1, v0.8.0-beta.2 … v0.8.0", [
    "Über: „WebSuite 0.8.0“ — technische Details: Core 1.3.2",
    "Server folgen den Tags von WebSuite, nicht mehr denen des Core",
    "einmaliger Umstieg im Updater (heute folgen sie v1.x)"], "planned")

d.edge("c14", "lock", "npm run core:update 1.3.2", src_side="r", dst_side="l")
d.edge("lock", "c15", "Core-Änderung nötig?",
       src_side="l", dst_side="r", dashed=True, points=[(480, 170), (480, 334)])

d.box("regel", 40, 480, 1080, 46, "Fehlt dem Core etwas Allgemeines (Sicherheit, Anbindung, ein Platz): im Core-Repository, dann neue Core-Version. Sonst: products/websuite oder ein Modul.", [], "note")
d.legende(40, 570, waagerecht=True)
d.write(os.path.join(HIER, "..", "2-repositories.drawio.svg"))
