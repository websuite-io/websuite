# ERPNext 0.8 — Mahnungen und E-Rechnung

**Status:** ○ geplant. Gewünscht am 22.10.2026. Braucht [ERPNext 0.3](../v0-3/index.md)
(Rechnungen erstellen).

Gerechnet wird weiter in ERPNext — dort gibt es Mahnwesen (*Dunning*) und, mit der App
*eu_einvoice*, E-Rechnungen. Die WebSuite zeigt und löst aus.

| Punkt | Aufwand | Status |
|---|---|---|
| Offene Posten mit Fälligkeit und Mahnstufe; „Mahnen“ legt in ERPNext die Mahnung an und schickt sie per Mail | 1½ Tage | ○ |
| Mahnstufen und Fristen unter den Einstellungen des Moduls (Vorlagen in ERPNext) | ½ Tag | ○ |
| E-Rechnung: XRechnung und ZUGFeRD beim Buchen (Frappe-App `eu_einvoice`, Installation über [ERPNext 0.2](../v0-2/index.md)), Prüfung vor dem Versand | 2 Tage | ○ |
| Eingehende E-Rechnungen lesen (XML im Anhang) und als Eingangsrechnung anlegen | 1½ Tage | ○ |

**Fertig, wenn** eine überfällige Rechnung aus der WebSuite gemahnt und eine Rechnung als
XRechnung verschickt werden kann.
