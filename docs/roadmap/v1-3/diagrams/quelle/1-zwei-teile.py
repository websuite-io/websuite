# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("WebSuite = Modulstack + Libre Workspace", 1000, 640,
            "Zwei Teile. Libre Workspace bleibt unverändert — wir erweitern es nur.")

d.box("browser", 140, 90, 240, 46, "Browser", [], "plain")

d.group("ms", 40, 170, 440, 420, "Modulstack — unser Code")
d.box("kern", 70, 210, 380, 70, "Kern", [
    "Rahmen, Registry, Installer, Widgets",
    "neu in 1.3: Anmeldung per OIDC, Fenster"], "core")
d.box("fertig", 70, 296, 180, 86, "Module, gebaut", [
    "dashboard",
    "scripts · crm"], "module")
d.box("neu", 266, 296, 184, 86, "Module, neu", [
    "desktop · store",
    "kopfzeile · libreworkspace"], "planned")
d.box("erw", 70, 400, 380, 116, "LW-Erweiterung", [
    "liegt im Modul libreworkspace/server/",
    "eigener Dienst neben dem LW-Portal",
    "eigenes Debian-Paket",
    "ändert keine Datei von Libre Workspace"], "planned")

d.group("lw", 540, 170, 420, 420, "Libre Workspace — unverändert aus Upstream")
d.box("lwbox", 570, 300, 360, 130, "Libre Workspace", [
    "Portal (portal.$DOMAIN bleibt)",
    "Benutzer, Gruppen, 2FA (Samba AD)",
    "OIDC-Anbieter",
    "Apps per Skript, Aufgaben, Backups"], "fremd")
d.box("apt", 570, 456, 360, 86, "Updates", [
    "kommen per apt direkt von Upstream",
    "— nichts zusammenzuführen"], "fremd")

d.edge("browser", "kern", "websuite.$DOMAIN", src_side="b", dst_side="t")
d.edge("kern", "neu", "", src_side="b", dst_side="t")
d.edge("neu", "erw", "", src_side="b", dst_side="t")
d.edge("erw", "lwbox", "nutzt, ändert nicht", src_side="r", dst_side="l")
d.edge("kern", "lwbox", "Anmeldung per OIDC", src_side="r", dst_side="t",
       points=[(750, 245)], dashed=True)

d.legende(40, 612, waagerecht=True)
d.write(os.path.join(HIER, "..", "1-zwei-teile.drawio.svg"))
