# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("Ein Update von Libre Workspace", 1000, 470,
            "Weil wir Libre Workspace nicht ändern, kommt eine neue Version einfach per apt — ohne Zusammenführen.")

d.box("up", 40, 110, 260, 90, "Upstream veröffentlicht", [
    "Libre Workspace 26.5"], "fremd")
d.box("apt", 370, 110, 260, 90, "apt upgrade", [
    "ersetzt nur Libre Workspace",
    "unser Paket bleibt, wie es ist"], "fremd")
d.box("check", 700, 110, 260, 90, "Unser Dienst startet", [
    "prüft: passt die LW-Version?"], "planned")

d.box("ok", 560, 270, 200, 90, "passt", [
    "läuft weiter"], "planned")
d.box("nein", 780, 270, 200, 90, "passt nicht", [
    "meldet es laut —",
    "kein stiller Fehler"], "luecke")

d.box("frueher", 40, 270, 440, 110, "Früher (Fork)", [
    "Upstream-Stand in den Fork zusammenführen,",
    "Konflikte in geänderten Dateien lösen,",
    "eigenes Paket neu bauen"], "luecke")

d.edge("up", "apt", "")
d.edge("apt", "check", "")
d.edge("check", "ok", "", src_side="b", dst_side="t")
d.edge("check", "nein", "", src_side="b", dst_side="t")

d.legende(40, 440, waagerecht=True)
d.write(os.path.join(HIER, "..", "3-updates.drawio.svg"))
