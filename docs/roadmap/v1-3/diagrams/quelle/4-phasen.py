# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("Der Weg in fünf Phasen", 1240, 380,
            "Jede Phase endet mit etwas, das läuft. WebSuite 0.7 wird vorher fertig gebaut, nichts abgebrochen.")

PHASEN = [
    ("1 · Vorbereitung", ["WebSuite 0.7 fertig", "Fork einfrieren", "Fehler an Upstream melden", "Kern-Versionen angleichen"]),
    ("2 · Ohne Server", ["Fensterarten im Kern", "Modul desktop", "Kacheln öffnen im Fenster"]),
    ("3 · Brücke", ["LW-Erweiterung als Dienst", "Anmeldung per OIDC", "libreworkspace 0.1", "store 0.1"]),
    ("4 · Umstieg", ["eigenes Paket auf", "unverändertem LW", "websuite.$DOMAIN zeigt", "Modulstack, Fork aus"]),
    ("5 · Rest", ["App-Fenster-Erweiterungen", "Benutzer, Gruppen, Backups", "Rollen, Vorlagen", "Deutsch und Englisch"]),
]
x = 40
for i, (titel, zeilen) in enumerate(PHASEN):
    d.box(f"p{i}", x, 100, 210, 136, titel, zeilen, "planned")
    if i:
        d.edge(f"p{i-1}", f"p{i}", "")
    x += 238

d.legende(40, 330, waagerecht=True)
d.write(os.path.join(HIER, "..", "4-phasen.drawio.svg"))
