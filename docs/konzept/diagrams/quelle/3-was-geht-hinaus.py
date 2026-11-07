# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Was geht hinaus", 1240, 800,
            "Was diesen Rechner verlässt — und ob die App es sagt. Roter Pfeil: sie sagt es nicht.")

d.box("sauber", 40, 110, 300, 430, "Was auffällig nicht hinausgeht", [
    "Keine einzige fremde Adresse im eigenen",
    "Quelltext.",
    "",
    "Keine Fremdschriften — die Lesehilfe-Schrift",
    "liegt selbst im Haus.",
    "",
    "Kein Auslieferungsnetz in der Startseite.",
    "",
    "Keine Messung, keine Rückmeldung,",
    "kein Absturzbericht.",
    "",
    "Kein Netzzugriff im Server — es ist nicht",
    "einmal ein Werkzeug dafür vorhanden.",
    "",
    "Kein Schlüssel und kein Skripttext im",
    "Browser-Speicher; dort nur Gerätesachen.",
    "",
    "Keine Darstellung von fremdem HTML.",
    "",
    "Das ist selten. Es gehört genannt, bevor",
    "nebenan steht, was fehlt."], "module")

d.group("rechner", 370, 110, 380, 430, "Mein Rechner")
d.box("app", 390, 160, 340, 80, "Die App", [
    "Das Fenster und der eigene Server.",
    "Sie sprechen nur miteinander —",
    "über die eine Leitung aus Skizze 1."], "core")
d.box("browser", 390, 268, 340, 252, "Der Browser", [
    "Hier läuft alles, was man sieht —",
    "und hier gehen fünf von fünf",
    "Abflüssen los. Keiner davon",
    "geht vom Server aus.",
    "",
    "Vier davon sind Vorgaben,",
    "keine Entscheidungen des",
    "Benutzers.",
    "",
    "Der teuerste, die Erkennung,",
    "sagt seit 0.7, wohin das",
    "Audio geht."], "plain")

ZEILEN = [
    ("f1", "Server des Browser-Herstellers", [
        "Was fliesst: Rohaudio der eigenen Stimme, bei jeder",
        "Übung mit Erkennung, solange „automatisch\" oder",
        "„Web Speech\" gewählt ist — in Chrome zu Google.",
        "Sagt die App es? Ja, bei jeder Wahl (seit 0.7)."], False),
    ("f2", "Server des Browser-Herstellers", [
        "Was fliesst: Skripttext — beim Vorlesen eines Einwands,",
        "wenn der Browser eine Netzstimme wählt.",
        "Sagt die App es? Nein."], True),
    ("f3", "Modellspeicher eines Fremden", [
        "Was fliesst: kein Inhalt, aber Adresse, Zeitpunkt und",
        "mehrere hundert Megabyte Modell — beim ersten Start",
        "der lokalen Erkennung.",
        "Sagt die App es? Halb: die Zusage gilt fürs Audio."], False),
    ("f4", "Auslieferungsnetz eines Fremden", [
        "Was fliesst: die Rechenlaufzeit der lokalen Erkennung.",
        "Selbst zu hosten ist durch eine Einstellung verbaut —",
        "der erste Start braucht Netz, zwingend.",
        "Sagt die App es? Nein."], True),
    ("f5", "Jeder beliebige Host", [
        "Was fliesst: was eine Adresse im freien Gestaltungs-CSS",
        "anfordert. Zweimal eingehängt, einmal vor der Anmeldung.",
        "Heute selbstverursacht — am Tag X ein offener Kanal.",
        "Sagt die App es? Nein."], True),
]
for i, (nid, titel, zeilen, stumm) in enumerate(ZEILEN):
    y = 110 + i * 96
    d.box(nid, 850, y, 350, 86, titel, zeilen, "fremd")
    d.edge("browser", nid, "", points=[(790, 394), (790, y + 43)],
           src_side="r", dst_side="l", alarm=stumm, dashed=not stumm)

d.box("pointe", 40, 600, 1160, 100, "Das Haus ist sauber. Die Fenster stehen offen.", [
    "Alles, was die App selbst tut, bleibt im Haus: ein Ursprung, ein Weg hinein, kein fremder Dienst, keine Messung.",
    "Was hinausgeht, geht am Haus vorbei — der Browser spricht mit einem Dritten, und weder die Leitung noch der Server erfahren davon.",
    "Vier der fünf Abflüsse sind Vorgaben, die niemand gewählt hat. Beim teuersten, dem Audio der eigenen Stimme,",
    "sagt die Oberfläche seit 0.7 bei jeder Wahl, wohin es geht; bei drei anderen sagt sie noch kein Wort."], "note")

d.legende(40, 742, waagerecht=True)
d.label(700, 753, "roter Pfeil: die App sagt nicht, dass das passiert   ·   "
                  "gestrichelt: sie sagt es halb", 10.5, color="#6b7280")
d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "3-was-geht-hinaus.drawio.svg"))
