#!/bin/bash
#
# Eine Skizze ansehen, ohne draw.io zu oeffnen.
#
#   core/tools/vorschau.sh docs/konzept/diagrams/1-schichten.drawio.svg
#
# Der Umweg ueber eine quadratische Kopie ist noetig, weil qlmanage nur
# quadratisch denkt und ein breites Bild sonst rechts abschneidet.
f="$1"; w=$(grep -o 'width="[0-9]*"' "$f" | head -1 | tr -dc 0-9); h=$(grep -o 'height="[0-9]*"' "$f" | head -1 | tr -dc 0-9)
m=$(( w > h ? w : h ))
sed -E "s/ width=\"$w\" height=\"$h\" viewBox=\"0 0 $w $h\"/ width=\"$m\" height=\"$m\" viewBox=\"0 0 $m $m\"/" "$f" > /tmp/vorschau.svg
rm -f /tmp/vorschau.svg.png; qlmanage -t -s 1600 -o /tmp /tmp/vorschau.svg >/dev/null 2>&1; echo /tmp/vorschau.svg.png
