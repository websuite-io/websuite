# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("Was aus dem WebSuite-Repository wird", 1100, 620,
            "Heute links ein Fork von Libre Workspace mit drei Teilen. Jeder Teil bekommt genau ein Ziel.")

d.group("heute", 40, 80, 380, 420, "Heute: Repository websuite-io/WebSuite (Fork)")
d.box("fe", 70, 120, 320, 100, "websuite-frontend", [
    "Desktop, Fenster, Taskleiste",
    "App-Center, App-Fenster, Aufgaben",
    "Einrichtungs-Assistent, Admin-Portal"], "plain")
d.box("api", 70, 240, 320, 86, "portal/websuite", [
    "Server-API /api/v2",
    "Einrichtungs-Skripte"], "plain")
d.box("patch", 70, 346, 320, 116, "≈11 Änderungen an LW-Dateien", [
    "Fehlerkorrekturen",
    "Aufgaben ohne Geheimnisse",
    "Paket (deb/, build_deb.sh)"], "luecke")

d.box("z1", 660, 110, 400, 100, "Modulstack: Module und Erweiterungen", [
    "desktop · dashboard · store",
    "libreworkspace (+ Erweiterungen env,",
    "files, docker, plugin-bridge)"], "planned")
d.box("z2", 660, 230, 400, 100, "Modulstack: LW-Erweiterung", [
    "modules/libreworkspace/server/",
    "eigener Dienst, eigenes Paket"], "planned")
d.box("z3", 660, 350, 400, 112, "Upstream oder Erweiterung", [
    "Fehler → Vorschlag an Libre Workspace",
    "Eigenes → in der Erweiterung nachgebaut",
    "Paket → eigenes Paket statt Umbau"], "planned")

d.edge("fe", "z1", "alles übernehmen", src_side="r", dst_side="l")
d.edge("api", "z2", "herauslösen", src_side="r", dst_side="l")
d.edge("patch", "z3", "einzeln einordnen", src_side="r", dst_side="l")

d.label(40, 530, "Danach: Fork stillgelegt — es bleiben Modulstack und ein unverändertes Libre Workspace.", 12, bold=True)
d.legende(40, 590, waagerecht=True)
d.write(os.path.join(HIER, "..", "2-was-wohin.drawio.svg"))
