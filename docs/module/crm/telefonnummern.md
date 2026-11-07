# Telefonnummern

Eine Nummer wird **in Teilen** gespeichert, nie als zusammengesetzter Freitext — so lässt
sich daraus ohne Raten ein `tel:`-Link bauen. Diese Seite ist die maßgebliche Regel; der
Server ([`phone.py`](../../../modules/crm/backend/phone.py)) und der Browser
([`phone.ts`](../../../modules/crm/frontend/lib/phone.ts)) rechnen dieselbe, und beide Tests
prüfen dieselben Beispiele.

!!! note "Annahme"

    Die Funktionsliste verweist auf eine bestehende Projektdokumentation zur
    Nummernzusammensetzung. Die gibt es nicht; diese Regel ist deshalb neu aufgestellt —
    E.164 mit getrennter Vorwahl. Weicht die gewünschte Regel ab, ändert man sie hier und in
    beiden Dateien.

## Die Teile

| Feld | Beispiel | Regel |
|---|---|---|
| `phone_country` | `+49` | Plus, dann eine Ziffer außer 0, höchstens vier Ziffern |
| `phone_area` | `30` | Orts- oder Netzvorwahl **ohne** führende 0 |
| `phone_number` | `1234567` | nur Ziffern, Pflicht, sobald eine Vorwahl da ist |
| `phone_extension` | `12` | Durchwahl, nur Ziffern, optional |

## Wählen und Anzeigen

| Teile | Wählen (`tel:`) | Anzeigen |
|---|---|---|
| `+49` · `30` · `1234567` | `tel:+49301234567` | `+49 30 1234567` |
| `+49` · `30` · `1234567` · `12` | `tel:+49301234567;ext=12` | `+49 30 1234567-12` |
| `+49` · `151` · `23456789` | `tel:+4915123456789` | `+49 151 23456789` |
| `+43` · `1` · `5875432` | `tel:+4315875432` | `+43 1 5875432` |

Gewählt wird E.164, die Durchwahl nach RFC 3966 (`;ext=`). Die Anzeige ist nur zum Lesen.

## Nichts wird still verändert

Eine führende 0 in der Vorwahl, ein Land ohne Plus oder Leerzeichen in der Nummer sind
**Fehler**: das Formular zeigt sie, der Server lehnt sie mit 400 ab, und es entsteht kein
`tel:`-Link. Sie still zu „reparieren“ hieße, aus einer falsch erfassten Nummer eine andere
zu wählen.
