# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Modul und Plattform", 1120, 920,
            "Fünf Steckplätze: was ein Modul geschenkt bekommt, was es selbst mitbringt — und welche zwei heute wackeln.")

L, LW, R, RW, TRENNER = 40, 500, 620, 480, 582
d.label(L, 96, "Die Plattform hält den Steckplatz", 11, bold=True, color="#6b7280")
d.label(R, 96, "Das Modul bringt den Stecker", 11, bold=True, color="#6b7280")

STECKPLAETZE = [
    ("1 · Anmeldung und Navigation", [
        "Bekommt: Eintrag in der Seitenleiste, Kachel auf der Übersicht,",
        "eigene Endpunkte erreichbar — und die Plattform kennt das Modul trotzdem nicht"],
     "Kennung · Name · Symbol · Pfad · Reihenfolge · Unterpunkte", [
        "Mehr liest die Navigation nicht. Deshalb sieht sie auch nicht,",
        "ob dahinter eine gebaute Seite oder ein geladenes Bündel sitzt."], "core"),
    ("2 · Tabellen", [
        "Bekommt: Lesen, Schreiben, Filtern, Sortieren — mit Eigentumsprüfung",
        "und ohne dafür eine einzige Zeile zu schreiben"],
     "Je Tabelle eine Beschreibung", [
        "Welche Spalten es gibt, welche nur lesbar sind, welche festgesetzt,",
        "wie das Eigentum läuft, woher eine abgeleitete Spalte kommt."], "core"),
    ("3 · Einstellungen", [
        "Bekommt: eine eigene Zeile je Benutzer, einen Reiter, Entwurf gegen",
        "Gespeichert, gemeinsames Speichern in einer Transaktion"],
     "Die eigenen Felder, Vorgaben und Abschnitte", [
        "Meldet sie samt Reiter an seinem Eintrag an. Die Plattform rechnet",
        "damit, ohne ein einziges Feld zu kennen."], "core"),
    ("4 · Sicherung", [
        "Bekommt: Format, Reihenfolge, eine Transaktion, Aufräumen nach einem",
        "Abbruch, und dass alte Sicherungen lesbar bleiben"],
     "Was hinein, welche Dateien, wie geleert, wie zurückgelesen", [
        "Beim Einlesen gilt dieselbe Regel wie überall: nur eigene Zeilen.",
        "Eine fremde Kennung in der Datei wird übersprungen, nicht übernommen."], "core"),
    ("5 · Aussehen", [
        "Bekommt: Design, Helligkeit und Akzentfarbe ohne eine Zeile Absprache —",
        "wer nur die benannten Farben benutzt, erbt alles und merkt nichts"],
     "Nichts.", [
        "Das ist der ganze Punkt dieses Steckplatzes: der einzige, für den",
        "ein Modul gar nichts tun muss."], "core"),
]
for i, (ltitel, lzeilen, rtitel, rzeilen, art) in enumerate(STECKPLAETZE):
    y = 110 + i * 86
    d.box(f"s{i}", L, y, LW, 76, ltitel, lzeilen, art if art == "luecke" else "core")
    d.box(f"m{i}", R, y, RW, 76, rtitel, rzeilen, art if art == "luecke" else "module")
    d.edge(f"m{i}", f"s{i}", "", src_side="l", dst_side="r")

d.divider(TRENNER, 110, 540, "die Modulgrenze", label_unten=True)

d.box("geschenkt", L, 566, LW, 160, "Geschenkt", [
    "Eigentum — an jeder Zeile und jeder Datei, ohne eine Prüfung zu schreiben",
    "Der Anmeldewächter auf jeder Seite",
    "Navigation und Übersichtskachel",
    "Design, Helligkeit, Akzentfarbe",
    "Lesen, Schreiben, Filtern, Sortieren über einen Weg",
    "Dateien hinauf und hinunter, besitzgeprüft",
    "Der Sicherungsrahmen samt Transaktion",
    "Einstellungen in einem Schreibvorgang"], "core")
d.box("mitbringen", R, 566, RW, 160, "Selbst mitbringen", [
    "Die Modelle und ihre Tabellenbeschreibungen",
    "Die eigenen Seiten",
    "Die Fachregeln — und zwar als reine Funktionen, sonst ungeprüft",
    "Den Sicherungsbeitrag, in beide Richtungen",
    "Alles Mehrzeilige oder Dateiberührende als eigenen Endpunkt",
    "Das Aufräumen eigener Dateien beim Löschen",
    "Die Begrenzung eigener Abfragen",
    "Die eigenen Einstellungsfelder"], "module")

d.box("regeln", L, 744, LW, 130, "Die drei Regeln an der Grenze", [
    "1 — Module importieren einander nie. Sie treffen sich nur in der",
    "Plattform. Ein Modul, das von einem anderen erbt, lässt sich nicht",
    "mehr deinstallieren.",
    "2 — Keine Fremdschlüssel über die Grenze. Lose Verweise zeigen beim",
    "Deinstallieren ins Leere, statt zu brechen.",
    "3 — Der Pfad ist das Gelenk: eingebaut unter eigenem Pfad, geladen",
    "unter gemeinsamem Vorsatz — und die Navigation sieht keinen Unterschied."], "note")

d.box("plugin", R, 744, RW, 130, "Die Türschwelle steht. Die Tür fehlt.", [
    "Gebaut und geprüft: Manifestprüfung, reservierte Kennungen, exakte",
    "Oberflächenfassung, Archivprüfung gegen Pfadausbruch, Symlinks und",
    "ZIP-Bombe — alles vor dem ersten entpackten Eintrag.",
    "Nicht gebaut: Lader, Werkzeugkasten, Pfadtabelle, der gemeinsame",
    "Pfad, Installationsoberfläche, Ordner.",
    "Und auch wenn es gebaut ist: die Berechtigungsliste ist eine",
    "Erklärung, keine Schranke. Installieren heisst vertrauen."], "planned")

d.legende(L, 896, waagerecht=True)
d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "4-modul-und-plattform.drawio.svg"))
