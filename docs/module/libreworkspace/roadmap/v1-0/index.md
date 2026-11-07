# Libre Workspace 1.0 — den Server ohne Portal verwalten

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) und [1.1](../../../../roadmap/v1-1/index.md)
(Server, HTTPS). Der Weg ist lang und steht schon in den Versionen 0.2 bis 0.10; 1.0 sagt nur,
welche davon nötig sind.

**Heute (0.1.3):** Verbindung, Apps als Kacheln, Aufgaben, Gesundheit mit Ausfällen und Bericht,
Uptime Kuma, Sicherungen durchsuchen und zurückspielen, Benutzer und Gruppen zum Teil; 79 Tests
im Modul und 509 im Dienst `server/`. Schreibende Wege noch nicht abgenommen. Bleibt bewusst
länger Beta.

## Was 1.0 aus den geplanten Versionen braucht

| Version | Für 1.0 | Warum |
|---|---|---|
| 0.1 Brücke (schreibend abnehmen) | ja | Grundlage |
| [0.3](../v0-3/index.md) Einrichtungs-Assistent | ja | der Umstieg vom Portal |
| [0.4](../v0-4/index.md) Benutzer, Gruppen, Backups | ja | Alltag des Administrators |
| [0.7](../v0-7/index.md) System (Updates, Neustart, Warnschwellen) | ja | ohne Updates kein Betrieb |
| [0.9](../v0-9/index.md) Mail und eigenes Konto | ja | häufigste Anfragen |
| [0.2](../v0-2/index.md), [0.5](../v0-5/index.md), [0.6](../v0-6/index.md), [0.8](../v0-8/index.md), [0.10](../v0-10/index.md) | nein | nach 1.0 oder als Erweiterung |

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Alle Lücken aus dem [Abgleich mit dem Portal](../abgleich.md)**, die zu 0.3, 0.4, 0.7, 0.9 gehören | in den Versionen | ○ |
| **Protokoll der Verwaltung:** wer hat wann Benutzer, Gruppen, Sicherungen geändert (Ereignisspeicher) | 1 Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`uptimekuma`** (gibt es) | — | ✅ vorhanden |
| **`libreworkspace.geraete`** (m23 aus [0.10](../v0-10/index.md)), **`libreworkspace.mehrere`** (mehrere Server, [0.5](../v0-5/index.md)) | je Version | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Schreibende Wege abnehmen** auf einem echten Server: jede Aktion einmal, mit Protokoll | 2 Tage | ○ |
| **Englisch vollständig** (heute nur Deutsch) | 2 Tage | ○ |
| **Sicherheit:** jede schreibende Aktion mit frischer Anmeldung und nicht mit API-Schlüssel; root schreibt nie in Bäume des Dienst-Benutzers; Review | 1½ Tage | ○ |
| **Handy:** Gesundheit und Aufgaben bei 390 px | ½ Tag | ○ |
| **Doku für Administratoren:** Umstieg vom Portal, was wo steht | 1 Tag | ○ |

**Aufwand bis 1.0:** etwa 8–10 Wochen einschließlich der genannten Versionen.

**Fertig, wenn** ein Administrator das Portal von Libre Workspace für den Alltag nicht mehr
öffnen muss und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
