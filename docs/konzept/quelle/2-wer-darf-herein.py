# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "quelle"))
from zeichnen import Diagram

d = Diagram("Wer darf herein", 1240, 800,
            "Vier Grenzen. Auf jeder genau eine Prüfung — weil es eine einzige Zugriffsregel gibt und keine Rollen.")

#: Zonen von aussen nach innen, dazwischen die Tore. Breiten so gewaehlt, dass
#: Zone plus Tor genau die Spalte darunter fuellen, in der die Pruefung steht.
ZW, TW, ZY, ZH = 176, 72, 160, 250
X = [40 + i * (ZW + TW) for i in range(5)]
SPALTE = ZW + TW - 10

d.label(40, 150, "aussen ▸", 10.5, bold=True, color="#9aa0a8")
d.label(1208, 150, "◂ innen", 10.5, bold=True, color="#9aa0a8", anchor="end")

d.box("z0", X[0], ZY, ZW, ZH, "Z0\nDie weite Welt", [
    "Jeder, der den",
    "Rechner erreicht.",
    "",
    "Heute leer: kein",
    "Server, kein Netz.",
    "Die einzige Mauer,",
    "die wirklich trägt —",
    "und sie ist Zufall,",
    "nicht Entwurf."], "fremd")
d.box("z1", X[1], ZY, ZW, ZH, "Z1\nDie Sitzung", [
    "Wer einen gültigen",
    "Sitzungskeks in",
    "einem Browser hält.",
    "",
    "Mehr gibt es nicht:",
    "keine Rollen, keine",
    "Gruppen, keine",
    "Freigaben."], "core")
d.box("z2", X[2], ZY, ZW, ZH, "Z2\nDeine Zeilen", [
    "Was dieses Konto",
    "besitzt — Zeilen",
    "und Dateien.",
    "",
    "Die Regel, die alles",
    "trägt. Sie ersetzt",
    "fünfundvierzig",
    "Einzelregeln der",
    "alten Cloud."], "core")
d.box("z3", X[3], ZY, ZW, ZH, "Z3\nDer Serverprozess", [
    "Alle Zeilen, alle",
    "Dateien, alle Konten.",
    "",
    "Hier gibt es keine",
    "innere Grenze mehr.",
    "Wer hier Code aus-",
    "führt, kann alles."], "core")
d.box("z4", X[4], ZY, ZW, ZH, "Z4\nDie Maschine", [
    "Datenbankdatei,",
    "Medienordner,",
    "Signierschlüssel.",
    "",
    "Rechte des Betriebs-",
    "systems — nicht von",
    "der App gesetzt."], "data")

# Die Tore selbst tragen nur ihre Nummer; was sie pruefen, steht darunter in
# derselben Spalte - sonst muesste der Text in 7 Zeichen passen.
for i in range(4):
    d.box(f"t{i + 1}", X[i] + ZW + 4, ZY + 48, TW - 8, ZH - 96, f"Tor\n{i + 1}", (), "wire")

PY_ = ZY + ZH + 24
d.box("p1", X[0], PY_, SPALTE, 112, "Tor 1 · Die Anmeldung", [
    "Das ganze Tor ist standardmässig zu.",
    "Sitzung, plus Rückfragenachweis bei",
    "jedem Schreiben.",
    "Offen: Anmelden (bewusst) und die",
    "Beschreibung des Tors (versehentlich).",
    "Keine Versuchsbegrenzung."], "plain")
d.box("p2", X[1], PY_, SPALTE, 112, "Tor 2 · Das Eigentum", [
    "Jede Abfrage fängt bei „deinen Zeilen\"",
    "an, bevor ein Filter angesehen wird.",
    "Was der Browser über Eigentum",
    "behauptet, wird beim Lesen über-",
    "sprungen und beim Schreiben über-",
    "schrieben — nicht übertragbar."], "plain")
d.box("p3", X[2], PY_, SPALTE, 112, "Tor 3 · Das Tor selbst", [
    "Erreichbar ist nur, was ein Modul",
    "angemeldet hat. Unbekannte Tabelle:",
    "gibt es nicht. Unbekannte Spalte:",
    "abgelehnt, nicht still ignoriert —",
    "ein Filter, der nichts tut, gäbe",
    "fremde Zeilen heraus."], "plain")
d.box("p4", X[3], PY_, SPALTE, 112, "Tor 4 · Das Betriebssystem", [
    "Die Rechte des Serverbenutzers.",
    "Nicht von der App gesetzt, und heute",
    "dieselben wie die des Menschen davor:",
    "es gibt keine Trennung zwischen",
    "„die App darf\" und „ich darf\"."], "plain")

# --- Was den Stapel nicht entlanggeht ---------------------------------------
d.box("zb", X[1], 66, 320, 64, "ZB · Das Fenster im Browser", [
    "Code, der in der Seite läuft — eigener wie fremder.",
    "Derselbe Ursprung heisst: dieselben Rechte."], "core")
d.edge("zb", "z1", "wer hier ist, ist in Z1", src_side="b", dst_side="t")

d.box("tuer", 740, 66, 330, 64, "Die zweite Tür · der Admin", [
    "Keine Lücke — die Definition der Rolle. Dieselbe",
    "Anmeldung, dieselbe fehlende Versuchsbegrenzung."], "note")
d.edge("tuer", "z3", "wer sie aufbekommt,\nbraucht Tor 1 bis 3 nicht",
       src_side="b", dst_side="t")

# Der eine Pfeil, der eine Grenze nicht passiert, sondern durchstoesst.
# Saubere rechte Winkel: hinaus, unter dem Tor hindurch, wieder hinein.
d.edge("z1", "z2", "Der Sicherungsimport fragt nicht,\nwem die Zeile gehört",
       points=[(X[1] + ZW + 16, ZY + ZH / 2), (X[1] + ZW + 16, ZY + ZH - 24),
               (X[2] - 16, ZY + ZH - 24), (X[2] - 16, ZY + ZH / 2)],
       src_side="r", dst_side="l", alarm=True)

d.box("tagx", 40, 584, 580, 148, "Der Tag X", [
    "Vier Posten aus diesem Bild sind heute harmlos — nicht weil sie behoben",
    "wären, sondern wegen zweier Tatsachen: es gibt genau ein Konto, und es",
    "gibt kein Netz.",
    "",
    "Beide enden am selben Tag. Der Server bringt das Netz, und ein Server ohne",
    "zweites Konto hat keinen Zweck. Der rote Pfeil oben und der fehlende",
    "Betriebsstand sind deshalb keine zwei Posten auf einer Liste — sie sind",
    "die Voraussetzung dafür, dass dieser Tag kommen darf."], "note")

d.box("grenzen", 640, 584, 568, 148, "Entwurfsgrenzen — ausdrücklich keine Lücken", [
    "Keine Rollen, kein Teilen, keine Teams. Eine Regel: Eigentum.",
    "Keine Selbstregistrierung — Konten legt der Admin an.",
    "Der Admin sieht alle Zeilen aller Benutzer.",
    "Ein Plugin bekommt alles: sein Servercode läuft in Z3, sein",
    "JavaScript im Fenster läuft in Z1 — mit der vollen Sitzung.",
    "Die Berechtigungsliste eines Plugins wird nirgends durchgesetzt;",
    "sie ist eine Erklärung, keine Schranke.",
    "Wer das für eine Mängelliste hält, „behebt\" den Zuschnitt."], "plain")

d.legende(40, 762, waagerecht=True)
d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "2-wer-darf-herein.drawio.svg"))
