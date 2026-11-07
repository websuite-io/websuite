# -*- coding: utf-8 -*-
"""
Erzeugt .drawio.svg-Dateien: eine Datei, die im Markdown als Bild erscheint und
in draw.io als Diagramm geoeffnet werden kann (das Modell steckt im
content-Attribut des <svg>).

Eine Beschreibung, zwei Ausgaben - damit Bild und Modell nicht auseinanderlaufen.

Gemeinsam genutzt von `docs/architektur/quelle/` und `docs/konzept/quelle/`.
Deshalb liegt die Datei eine Ebene hoeher als die Beschreibungen: zwei Kopien
waeren zwei Paletten, und die liefen beim ersten Nachziehen auseinander.
"""
from xml.sax.saxutils import escape, quoteattr

#: Fuellung, Rand, gestrichelt.
#:
#: Die letzten vier sind der **Fertigstand** und bedeuten in jedem Bild
#: dasselbe - das ist der Grund, warum jede Skizze nebenbei beantwortet, was es
#: schon gibt, ohne dass irgendwo eine Liste gepflegt werden muesste:
#:
#:   voll gefuellt      gebaut und geprueft   (core/module/data/logic/plain)
#:   gestrichelt blass  vorgesehen            (planned)
#:   rot umrandet       gebaut, traegt nicht  (luecke)
#:   grau, gestrichelt  gehoert uns nicht     (fremd)
PALETTE = {
    "group":    ("#f7f8fa", "#b9bec7", True),
    "core":     ("#e7f0fd", "#4a76c7", False),
    "module":   ("#e8f7ec", "#3f9c5a", False),
    "data":     ("#fff3e3", "#cf8a28", False),
    "logic":    ("#f4eafc", "#8a5bbf", False),
    "plain":    ("#ffffff", "#878d96", False),
    "planned":  ("#fdfdfe", "#9aa0a8", True),
    "note":     ("#fffbe8", "#d4c25a", False),
    "wire":     ("#eef1f4", "#5a6066", False),
    "luecke":   ("#fdecec", "#c0392b", False),
    "fremd":    ("#f2f2f3", "#7a7f87", True),
}
EDGE_STROKE = "#5a6066"
#: Fuer Pfeile, die eine Grenze nicht passieren, sondern durchstossen.
ALARM_STROKE = "#c0392b"


class Diagram:
    def __init__(self, name, width, height, subtitle=""):
        self.name, self.w, self.h, self.subtitle = name, width, height, subtitle
        self.nodes, self.edges = [], []
        self.lines, self.texts = [], []

    def box(self, nid, x, y, w, h, title, body=(), kind="plain", title_align="center"):
        noetig = 19 + 15 * len(title.split("\n")) + 4 + 13.5 * (len(body) - 1) + 4 if body else 30
        if body and h < noetig:
            print(f"  ZU NIEDRIG: {nid} h={h}, braucht {noetig:.0f}")
        if body and max((len(l) for l in body), default=0) * 5.35 > w - 22:
            print(f"  ZU BREIT: {nid} w={w}, braucht "
                  f"{max(len(l) for l in body) * 5.35 + 22:.0f}")
        self.nodes.append(dict(id=nid, x=x, y=y, w=w, h=h, title=title,
                               body=list(body), kind=kind, align=title_align))
        return nid

    def group(self, nid, x, y, w, h, title):
        self.nodes.insert(0, dict(id=nid, x=x, y=y, w=w, h=h, title=title,
                                  body=[], kind="group", align="left"))
        return nid

    def edge(self, src, dst, label="", points=(), dashed=False,
             src_side=None, dst_side=None, alarm=False):
        """`alarm=True` faerbt den Pfeil rot - fuer eine Grenze, die er nicht
        passiert, sondern durchstoesst."""
        self.edges.append(dict(src=src, dst=dst, label=label,
                               points=list(points), dashed=dashed,
                               src_side=src_side, dst_side=dst_side,
                               alarm=alarm))

    def divider(self, x, y0, y1, label="", label_unten=False):
        """
        Eine senkrechte Trennlinie durch mehrere Baender - die Modulgrenze.

        Keine Kante zwischen zwei Kaesten, sondern eine Linie im Raum: sie
        trennt, statt zu verbinden, und haengt an keinem Knoten.

        `label_unten` setzt die Beschriftung ans untere Ende. Oben steht sonst
        die Zweckzeile des Bandes, und zwei Texte an derselben Stelle sind
        schlechter lesbar als einer.
        """
        self.lines.append(dict(x=x, y0=y0, y1=y1, label=label,
                               label_unten=label_unten))

    def label(self, x, y, text, size=11, bold=False, anchor="start",
              color="#4b5159"):
        """Freier Text ohne Kasten - Beschriftungen, Legendeneintraege."""
        self.texts.append(dict(x=x, y=y, text=text, size=size, bold=bold,
                               anchor=anchor, color=color))

    #: Was die vier Fertigstaende in der Legende heissen. Reihenfolge ist
    #: Absicht: von „steht" nach „gibt es nicht".
    LEGENDE = (
        ("core", "gebaut und geprüft"),
        ("planned", "vorgesehen, nicht gebaut"),
        ("luecke", "gebaut, trägt aber nicht"),
        ("fremd", "gehört uns nicht"),
    )

    def legende(self, x, y, waagerecht=False):
        """
        Die vier Fertigstände, in jedes Bild gesetzt.

        Dadurch kann kein Bild mehr behaupten, als stimmt: wer einen
        Kasten zeichnet, muss sich fuer eine Farbe entscheiden.
        """
        self.label(x, y - 11, "Fertigstand", 10.5, bold=True, color="#6b7280")
        links = x
        for i, (kind, text) in enumerate(self.LEGENDE):
            oben = y if waagerecht else y + i * 21
            self.nodes.append(dict(id=f"legende-{kind}", x=links, y=oben, w=22, h=14,
                                   title="", body=[], kind=kind, align="center"))
            self.label(links + 29, oben + 11, text, 10.5)
            if waagerecht:
                links += 29 + len(text) * 5.4 + 26
        return y + (21 if waagerecht else len(self.LEGENDE) * 21)

    # --- Geometrie ---------------------------------------------------------
    def _n(self, nid):
        for n in self.nodes:
            if n["id"] == nid:
                return n
        raise KeyError(nid)

    @staticmethod
    def _anchor(n, side):
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        return {"t": (x + w / 2, y), "b": (x + w / 2, y + h),
                "l": (x, y + h / 2), "r": (x + w, y + h / 2)}[side]

    def _sides(self, e):
        a, b = self._n(e["src"]), self._n(e["dst"])
        first = e["points"][0] if e["points"] else (b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
        last = e["points"][-1] if e["points"] else (a["x"] + a["w"] / 2, a["y"] + a["h"] / 2)
        s = e["src_side"] or self._pick(a, first)
        d = e["dst_side"] or self._pick(b, last)
        return s, d

    @staticmethod
    def _pick(n, toward):
        cx, cy = n["x"] + n["w"] / 2, n["y"] + n["h"] / 2
        dx, dy = toward[0] - cx, toward[1] - cy
        if abs(dx) * n["h"] > abs(dy) * n["w"]:
            return "r" if dx > 0 else "l"
        return "b" if dy > 0 else "t"

    # --- SVG ---------------------------------------------------------------
    def svg_body(self):
        out = []
        for n in self.nodes:
            fill, stroke, dashed = PALETTE[n["kind"]]
            dash = ' stroke-dasharray="6 4"' if dashed else ""
            out.append(
                f'<rect x="{n["x"]}" y="{n["y"]}" width="{n["w"]}" height="{n["h"]}" '
                f'rx="6" ry="6" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{dash}/>'
            )
            if n["kind"] == "group":
                out.append(self._text(n["x"] + 12, n["y"] + 21, n["title"],
                                      13, "#3c4149", bold=True, anchor="start"))
                continue
            if n["align"] == "left":
                tx, anchor = n["x"] + 11, "start"
            else:
                tx, anchor = n["x"] + n["w"] / 2, "middle"
            ty = n["y"] + (n["h"] / 2 + 4 if not n["body"] else 19)
            for i, line in enumerate(n["title"].split("\n")):
                out.append(self._text(tx, ty + i * 15, line, 12.5, "#23272e",
                                      bold=True, anchor=anchor))
            by = n["y"] + 19 + 15 * len(n["title"].split("\n")) + 4
            for i, line in enumerate(n["body"]):
                out.append(self._text(n["x"] + 11, by + i * 13.5, line, 10.5,
                                      "#4b5159", anchor="start"))
        # Zuletzt, weil ein Band sie sonst verdeckt - die Linie liegt in
        # der Rinne zwischen den Kaesten, kreuzt also keinen.
        for l in self.lines:
            out.append(f'<path d="M {l["x"]} {l["y0"]} L {l["x"]} {l["y1"]}" '
                       f'fill="none" stroke="#8d939c" stroke-width="1.4" '
                       f'stroke-dasharray="7 5"/>')
            if l["label"]:
                wdt = len(l["label"]) * 5.6 + 14
                ly = l["y1"] if l["label_unten"] else l["y0"]
                out.append(f'<rect x="{l["x"] - wdt / 2:.1f}" y="{ly - 9}" '
                           f'width="{wdt:.1f}" height="18" rx="3" fill="#ffffff" '
                           f'stroke="#8d939c" stroke-width="1"/>')
                out.append(self._text(l["x"], ly + 4, l["label"], 10.5,
                                      "#4b5159", bold=True, anchor="middle"))
        for e in self.edges:
            s, d = self._sides(e)
            p0 = self._anchor(self._n(e["src"]), s)
            p1 = self._anchor(self._n(e["dst"]), d)
            pts = [p0] + e["points"] + [p1]
            path = " ".join(f'{"M" if i == 0 else "L"} {x} {y}' for i, (x, y) in enumerate(pts))
            dash = ' stroke-dasharray="6 4"' if e["dashed"] else ""
            farbe = ALARM_STROKE if e["alarm"] else EDGE_STROKE
            spitze = "alarmspitze" if e["alarm"] else "spitze"
            breite = 2.2 if e["alarm"] else 1.6
            out.append(f'<path d="{path}" fill="none" stroke="{farbe}" '
                       f'stroke-width="{breite}"{dash} marker-end="url(#{spitze})"/>')
            if e["label"]:
                mx, my = self._mid(pts)
                lines = e["label"].split("\n")
                wdt = max(len(l) for l in lines) * 5.6 + 10
                hgt = len(lines) * 13 + 4
                out.append(f'<rect x="{mx - wdt / 2:.1f}" y="{my - hgt / 2:.1f}" '
                           f'width="{wdt:.1f}" height="{hgt:.1f}" rx="3" fill="#ffffff" '
                           f'stroke="{farbe if e["alarm"] else "#dfe2e7"}" stroke-width="1"/>')
                for i, line in enumerate(lines):
                    out.append(self._text(mx, my - hgt / 2 + 13 + i * 13, line, 10.5,
                                          farbe if e["alarm"] else "#4b5159",
                                          bold=e["alarm"], anchor="middle"))
        for t in self.texts:
            out.append(self._text(t["x"], t["y"], t["text"], t["size"], t["color"],
                                  bold=t["bold"], anchor=t["anchor"]))
        return "\n".join(out)

    @staticmethod
    def _mid(pts):
        i = len(pts) // 2
        if len(pts) % 2 == 1:
            return pts[i][0], pts[i][1]
        (x0, y0), (x1, y1) = pts[i - 1], pts[i]
        return (x0 + x1) / 2, (y0 + y1) / 2

    @staticmethod
    def _text(x, y, s, size, fill, bold=False, anchor="start"):
        """
        `xml:space="preserve"` ist nicht schmueckend: ohne das faltet SVG
        fuehrende Leerzeichen zusammen, und eine eingerueckte Spalte
        (`TUN    ① …`) verliert genau die Ausrichtung, wegen der sie da ist.
        """
        w = ' font-weight="600"' if bold else ""
        return (f'<text xml:space="preserve" x="{x}" y="{y}" '
                f'font-family="Helvetica, Arial, sans-serif" '
                f'font-size="{size}" fill="{fill}" text-anchor="{anchor}"{w}>{escape(s)}</text>')

    # --- mxGraph-Modell ----------------------------------------------------
    def mxfile(self):
        cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
        for n in self.nodes:
            fill, stroke, dashed = PALETTE[n["kind"]]
            if n["kind"] == "group":
                style = (f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};"
                         f"strokeColor={stroke};dashed=1;verticalAlign=top;align=left;"
                         f"spacingLeft=10;spacingTop=4;fontSize=13;fontStyle=1;"
                         f"fontColor=#3c4149;")
                value = n["title"]
            else:
                title = "<br>".join(escape(l) for l in n["title"].split("\n"))
                value = f"<b>{title}</b>"
                if n["body"]:
                    body = "<br>".join(
                        escape(l).replace("  ", "&nbsp;&nbsp;") for l in n["body"])
                    value += (f'<br><span style="font-size:10px;color:#4b5159">'
                              f'{body}</span>')
                style = (f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};"
                         f"strokeColor={stroke};fontSize=12;fontColor=#23272e;"
                         f"align=center;verticalAlign=middle;"
                         + ("dashed=1;" if dashed else ""))
            cells.append(
                f'<mxCell id={quoteattr(n["id"])} value={quoteattr(value)} '
                f'style={quoteattr(style)} vertex="1" parent="1">'
                f'<mxGeometry x="{n["x"]}" y="{n["y"]}" width="{n["w"]}" '
                f'height="{n["h"]}" as="geometry"/></mxCell>'
            )
        for i, l in enumerate(self.lines):
            style = ("endArrow=none;html=1;dashed=1;dashPattern=7 5;"
                     "strokeColor=#8d939c;strokeWidth=1.4;fontSize=10;fontStyle=1;"
                     "fontColor=#4b5159;labelBackgroundColor=#ffffff;verticalAlign=top;")
            cells.append(
                f'<mxCell id="trenner{i}" value={quoteattr(l["label"])} '
                f'style={quoteattr(style)} edge="1" parent="1">'
                f'<mxGeometry relative="1" as="geometry">'
                f'<mxPoint x="{l["x"]}" y="{l["y0"]}" as="sourcePoint"/>'
                f'<mxPoint x="{l["x"]}" y="{l["y1"]}" as="targetPoint"/>'
                f'</mxGeometry></mxCell>'
            )
        for i, t in enumerate(self.texts):
            align = {"start": "left", "middle": "center", "end": "right"}[t["anchor"]]
            style = (f"text;html=1;strokeColor=none;fillColor=none;align={align};"
                     f"verticalAlign=middle;fontSize={t['size']:.0f};"
                     f"fontColor={t['color']};"
                     + ("fontStyle=1;" if t["bold"] else ""))
            links = {"left": t["x"], "center": t["x"] - 90, "right": t["x"] - 180}[align]
            cells.append(
                f'<mxCell id="text{i}" value={quoteattr(t["text"])} '
                f'style={quoteattr(style)} vertex="1" parent="1">'
                f'<mxGeometry x="{links:.0f}" y="{t["y"] - 9:.0f}" width="180" '
                f'height="18" as="geometry"/></mxCell>'
            )
        for i, e in enumerate(self.edges):
            s, d = self._sides(e)
            exit_, entry = _port(s), _port(d)
            farbe = ALARM_STROKE if e["alarm"] else EDGE_STROKE
            style = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;"
                     f"strokeColor={farbe};strokeWidth={2.2 if e['alarm'] else 1.6};"
                     f"fontSize=10;"
                     f"fontColor={farbe if e['alarm'] else '#4b5159'};"
                     + ("fontStyle=1;" if e["alarm"] else "")
                     + f"labelBackgroundColor=#ffffff;"
                     f"exitX={exit_[0]};exitY={exit_[1]};exitDx=0;exitDy=0;"
                     f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;"
                     + ("dashed=1;" if e["dashed"] else ""))
            pts = "".join(f'<mxPoint x="{x}" y="{y}" as="points"/>' for x, y in [])
            arr = ""
            if e["points"]:
                arr = ("<Array as=\"points\">"
                       + "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in e["points"])
                       + "</Array>")
            cells.append(
                f'<mxCell id="e{i}" value={quoteattr(e["label"].replace(chr(10), " "))} '
                f'style={quoteattr(style)} edge="1" parent="1" '
                f'source={quoteattr(e["src"])} target={quoteattr(e["dst"])}>'
                f'<mxGeometry relative="1" as="geometry">{arr}{pts}</mxGeometry></mxCell>'
            )
        return (
            '<mxfile host="app.diagrams.net" agent="modulstack.app-Architekturskizze" version="24.7.17">'
            f'<diagram id={quoteattr(self.name)} name={quoteattr(self.name)}>'
            f'<mxGraphModel dx="1422" dy="800" grid="1" gridSize="10" guides="1" '
            f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
            f'pageWidth="{self.w}" pageHeight="{self.h}" math="0" shadow="0">'
            '<root>' + "".join(cells) + '</root></mxGraphModel></diagram></mxfile>'
        )

    def write(self, path):
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" content={quoteattr(self.mxfile())}>
<defs>
<marker id="spitze" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="{EDGE_STROKE}"/>
</marker>
<marker id="alarmspitze" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="{ALARM_STROKE}"/>
</marker>
</defs>
<rect width="100%" height="100%" fill="#ffffff"/>
{self._text(20, 32, self.name, 17, "#1b1f24", bold=True)}
{self._text(20, 50, self.subtitle, 11.5, "#6b7280") if self.subtitle else ""}
{self.svg_body()}
</svg>
'''
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg)
        print("geschrieben:", path)


def _port(side):
    return {"t": (0.5, 0), "b": (0.5, 1), "l": (0, 0.5), "r": (1, 0.5)}[side]
