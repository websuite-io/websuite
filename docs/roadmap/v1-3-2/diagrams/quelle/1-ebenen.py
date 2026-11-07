# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

HIER = os.path.dirname(os.path.abspath(__file__))
d = Diagram("Core, Erweiterungen, Module", 1160, 700,
            "Ein Muster überall: ein fester Teil, dazu Erweiterungen, die man einschaltet.")

d.group("ws", 40, 80, 760, 210, "WebSuite — websuite-io/websuite · Version 0.8")
d.box("mod", 70, 120, 330, 100, "Module (modules/)", [
    "CRM · Tickets · Kampagnen · Projekte",
    "Skript · Webseiten · Libre Workspace …",
    "je eigene Version, mit Erweiterungen"], "module")
d.box("wsext", 430, 120, 340, 140, "WebSuite-Erweiterungen", [
    "products/websuite/extensions/ · websuite.*",
    "Anmeldung über Libre Workspace",
    "Marke und Rechtliches",
    "Installation (get.sh), Einrichtung",
    "Pflicht im Produkt WebSuite"], "planned")
d.box("andere", 860, 120, 260, 100, "Eine andere App", [
    "products/meine-app",
    "eigene Erweiterungen, Module",
    "gleicher Core"], "planned")

d.group("ms", 40, 340, 1080, 280, "Modulstack — websuite-io/modulstack · Version 1.x · Vorlage für eigene Apps")
d.box("reg", 70, 376, 1020, 44, "Registry: Plätze für Erweiterungen und Module — Router, Tabellen, Rechte, Zeitpläne, Ereignisse, Verbindungsarten, Einstellungen, Texte", [], "core")
d.box("ext", 70, 436, 1020, 76, "Core-Erweiterungen (core/extensions/ · core.*) — einschaltbar", [
    "Verbindungsarten n8n, Nextcloud, ERPNext … · Webhooks nach außen · MCP · API-Schlüssel für Dritte",
    "Anmeldung über OIDC · Updates aus der App · Voll-Sicherung"], "planned")
d.box("sich", 70, 528, 320, 76, "Core: Sicherheit", [
    "Anmeldung, Rechte, frische Anmeldung",
    "CSRF, Bremse, Prüfungen — nie aus"], "core")
d.box("verb", 410, 528, 330, 76, "Core: Verbindungen", [
    "Mechanik, Geheimnisse",
    "Abrufe nach außen nur geprüft"], "core")
d.box("platt", 760, 528, 330, 76, "Core: Plattform", [
    "Shell, Einstellungen, Datenbank-API",
    "Installer, Sprachen, Design"], "core")

d.edge("mod", "reg", "melden sich an", src_side="b", dst_side="t")
d.edge("wsext", "reg", "füllen Plätze", src_side="b", dst_side="t")
d.edge("andere", "reg", "nutzt die Vorlage", src_side="b", dst_side="t", dashed=True)

d.box("regel", 40, 636, 1080, 44, "Nur WebSuite → WebSuite-Erweiterung · viele Apps → Core-Erweiterung · jede App oder Sicherheit → Core", [], "note")
d.write(os.path.join(HIER, "..", "1-ebenen.drawio.svg"))
