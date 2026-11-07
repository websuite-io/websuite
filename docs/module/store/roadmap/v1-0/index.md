# Store 1.0 — Updates, auf die man sich verlässt

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.2](../../../../roadmap/v1-3-2/index.md) (Einzel-Updates) und
[1.3.8](../../../../roadmap/v1-3-8/index.md). Davor kommen 0.2 (Pakete von Dritten) und 0.3
(Einzel-Updates), siehe [Roadmap](../index.md).

**Heute (0.1.1):** Entdecken, Installiert, Updates; signierter Katalog, Apps des Servers,
Installieren mit einem Klick, Sperre bei unpassendem Core oder fehlender Abhängigkeit, Kanal je
Modul; 25 Tests. Kein Englisch. Bleibt Beta, bis Updates einzeln und zurückrollbar sind.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Zurückrollen:** vorige Fassung eines Moduls wieder einspielen (Sicherung vor jedem Update) | 2 Tage | ○ |
| **Was ist neu je Fassung** im Detailblatt (aus „Neu in dieser Version“ der Modul-Roadmap, `neu.json`) | ½ Tag | ○ |
| **Automatisch nachts** (0.3) mit Bericht am Morgen | in 0.3 | ○ |
| **Veröffentlichen per Action** auf Forgejo: Paket bauen, signieren, Katalog aktualisieren | 1½ Tage | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| Keine. Der Store zeigt nur Module und Apps ([Grundsatz](../../../../konzept/erweiterungen.md)). | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Englisch vollständig** | 1 Tag | ○ |
| **Sicherheit:** Pakete von Dritten nur signiert, Prüfung vor dem Entpacken, Installieren mit frischer Anmeldung; Review | 1 Tag | ○ |
| **Tests:** Update scheitert mittendrin → alter Stand läuft weiter | 1 Tag | ○ |
| **Handy:** Katalog bei 390 px | ¼ Tag | ○ |
| **Doku für Administratoren:** Kanäle, Updates, Zurückrollen | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 2 Wochen nach 0.2 und 0.3.

**Fertig, wenn** ein Modul einzeln aktualisiert und bei Fehlern zurückgerollt wird und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
