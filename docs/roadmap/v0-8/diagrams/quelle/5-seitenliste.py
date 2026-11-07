# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Seitenliste wie in den Apple-Einstellungen", 1500, 1060,
            "Einstellungen und Modi eines Skripts: links die Liste, rechts der Inhalt; "
            "am Handy erst die Liste, dann die Seite. Entwurf, 16. Oktober 2026.")

def item(nid, x, y, w, text, selected=False, h=26):
    d.box(nid, x, y, w, h, text, kind="core" if selected else "planned", title_align="left")

# --- Einstellungen am Schreibtisch -------------------------------------------
d.box("a_top", 40, 100, 820, 34, "⊞  Modulstack                                        ☾  (E2)",
      kind="wire", title_align="left")
d.group("a_side", 40, 150, 230, 350, "Einstellungen")
d.box("a_find", 55, 180, 200, 28, "⌕  Suchen", kind="plain", title_align="left")
for i, (t, sel) in enumerate([("■ Darstellung  •", True), ("■ Üben", False),
                              ("■ Geräte", False), ("■ Daten", False),
                              ("■ Schnittstellen", False), ("■ Konto", False)]):
    item(f"a_i{i}", 55, 222 + i * 36, 200, t, sel)
d.box("a_head", 290, 150, 570, 50, "Darstellung          [Alles verwerfen]  [Speichern 1]",
      ["klebt oben – der Speichern-Knopf bleibt immer in Reichweite"], kind="planned",
      title_align="left")
d.box("a_s1", 290, 215, 570, 70, "Helligkeit", ["System · Hell · Dunkel"], kind="plain",
      title_align="left")
d.box("a_s2", 290, 300, 570, 70, "Akzentfarbe", ["Orange · Blau · Grün · Violett · Rose"],
      kind="plain", title_align="left")
d.box("a_s3", 290, 385, 570, 100, "Design", ["Farben je Helligkeit, eigenes CSS",
      "(Inhalt unverändert – nur der Rahmen ist neu)"], kind="plain", title_align="left")

# --- Einstellungen am Handy ----------------------------------------------------
d.group("b1", 920, 100, 250, 400, "1  Liste  (/settings)")
d.box("b1_t", 935, 130, 220, 30, "Einstellungen", kind="wire", title_align="left")
d.box("b1_f", 935, 170, 220, 26, "⌕  Suchen", kind="plain", title_align="left")
for i, t in enumerate(["■ Darstellung  ›", "■ Üben  ›", "■ Geräte  ›", "■ Daten  ›",
                       "■ Schnittstellen  ›", "■ Konto  ›"]):
    item(f"b1_i{i}", 935, 208 + i * 34, 220, t)
d.group("b2", 1210, 100, 250, 400, "2  Bereich  (?tab=geraete)")
d.box("b2_back", 1225, 130, 220, 30, "‹ Einstellungen", kind="planned", title_align="left")
d.box("b2_h", 1225, 170, 220, 30, "Geräte", kind="wire", title_align="left")
d.box("b2_c", 1225, 212, 220, 120, "Mikrofon und Kamera", ["Inhalt des Bereichs,",
      "volle Breite"], kind="plain", title_align="left")
d.edge("b1_i2", "b2_h", label="tippen", src_side="r", dst_side="l")
d.edge("b2_back", "b1_t", label="zurück", src_side="l", dst_side="r", dashed=True)

# --- Skript am Schreibtisch ------------------------------------------------------
d.box("c_top", 40, 570, 820, 34, "⊞  Modulstack / Skripte    Fällige Übung", kind="wire",
      title_align="left")
d.box("c_head", 40, 616, 820, 44, "Kaltakquise  v1.0  ⟳ 37/100          [⤓] [⇪] [←]",
      kind="plain", title_align="left")
d.group("c_side", 40, 675, 210, 315, "Modi")
for i, (t, sel) in enumerate([("■ Übersicht", False), ("■ Textmodus", False),
                              ("■ Audio-Üben", False), ("■ Gespräch", True),
                              ("■ Kette  🔒", False), ("■ Bearbeiten", False)]):
    item(f"c_i{i}", 55, 705 + i * 40, 180, t, sel, h=30)
d.box("c_main", 270, 675, 590, 315, "Inhalt des gewählten Modus", [
    "z. B. Gespräch üben: Varianten, Fortschritt, Start",
    "Kette gesperrt, bis der erste Abschnitt sitzt (Hinweis beim Zeigen)",
    "Videoskript: ohne Kette und Gespräch"], kind="plain")

# --- Skript am Handy -----------------------------------------------------------------
d.group("e1", 920, 570, 250, 420, "1  Übersicht  (/scripts/<id>)")
d.box("e1_h", 935, 600, 220, 40, "Kaltakquise  v1.0", kind="plain", title_align="left")
for i, t in enumerate(["■ Textmodus  ›", "■ Audio-Üben  ›", "■ Gespräch  ›",
                       "■ Kette  🔒", "■ Bearbeiten  ›"]):
    item(f"e1_i{i}", 935, 652 + i * 34, 220, t)
d.box("e1_c", 935, 830, 220, 140, "Übersicht", ["Kennzahlen, Abschnitte –",
      "wie heute, unter der Liste"], kind="plain", title_align="left")
d.group("e2", 1210, 570, 250, 420, "2  Modus  (…/conversation)")
d.box("e2_back", 1225, 600, 220, 30, "‹ Übersicht", kind="planned", title_align="left")
d.box("e2_c", 1225, 642, 220, 328, "Gespräch üben", ["Inhalt des Modus,",
      "volle Breite; die Bedien-", "leiste bleibt unten frei"], kind="plain",
      title_align="left")
d.edge("e1_i2", "e2_c", label="tippen", src_side="r", dst_side="l")
d.edge("e2_back", "e1_h", label="zurück", src_side="l", dst_side="r", dashed=True)

# Die grossen Rahmen zuletzt: `group` legt jeden Rahmen nach ganz hinten, und
# der zuletzt angelegte liegt zuunterst - so bleiben die inneren sichtbar.
d.group("a", 20, 70, 860, 450, "Einstellungen – Schreibtisch (ab 768 px)")
d.group("b", 900, 70, 580, 450, "Einstellungen – Handy (unter 768 px)")
d.group("c", 20, 540, 860, 470, "Skript – Schreibtisch (ab 1024 px)")
d.group("e", 900, 540, 580, 470, "Skript – Handy und Tablett (unter 1024 px)")

d.legende(40, 1040, waagerecht=True)
d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "5-seitenliste.drawio.svg"))
