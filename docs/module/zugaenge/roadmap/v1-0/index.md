# Zugänge 1.0 — Zugänge je Kunde, mit Protokoll

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md). Davor kommen [0.2](../v0-2/index.md) (Tresor je
Kunde) und [0.3](../v0-3/index.md) (Send am Kontakt und Ticket) — zusammen sind sie fast das ganze
Modul.

**Heute (0.1):** Verbindung zu Vaultwarden, „Neues Send“ öffnet Vaultwarden im Fenster; 6 Tests.
Faktisch ein Verweis. Bleibt bewusst länger Beta: Geheimnisse sind der heikelste Bereich.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Tresor je Kunde** ([0.2](../v0-2/index.md)): Zugänge an Organisation und Webseite, gelesen aus Vaultwarden | in 0.2 | ○ |
| **Send aus der WebSuite** ([0.3](../v0-3/index.md)) über die API, Link in Mail oder Antwort | in 0.3 | ○ |
| **Ablauf und Wechsel:** Erinnerung, wenn ein Zugang älter als X Monate ist; „gewechselt“ vermerken | 1 Tag | ○ |
| **Mitarbeiter geht:** Liste der Zugänge, die eine Person gesehen hat, als Aufgabe zum Wechseln | 1 Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`vaultwarden`** (gibt es); später ein zweiter Anbieter (Passbolt) am selben Platz | 2 Tage | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Sicherheit:** Geheimnisse nie in der Datenbank der WebSuite, nie im Protokoll, nie in der Sicherung; Ansehen mit frischer Anmeldung; nicht mit API-Schlüssel und nicht über MCP; externes Review | 2 Tage | ○ |
| **Protokoll:** wer hat welchen Zugang wann angesehen oder gesendet, nur für Administratoren | in 0.2 | ○ |
| **Tests:** Rechte je Kunde, Protokoll lückenlos, Erweiterung aus → nichts erreichbar | 1 Tag | ○ |
| **Sprachen, Handy:** de/en, 390 px | ½ Tag | ○ |
| **Doku für Nutzer:** Zugang sicher senden, was die WebSuite speichert und was nicht | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 4 Wochen einschließlich 0.2 und 0.3.

**Fertig, wenn** jeder Zugang eines Kunden an seiner Organisation steht, jedes Ansehen
protokolliert ist, das Review keine offenen Punkte hat und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
