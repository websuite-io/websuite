# Frappe 1.0 — die Instanz im Griff

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) + Libre Workspace 1.0. Davor schließen
[0.1](../v0-1/index.md) und [0.2](../v0-2/index.md) ab.

**Heute (0.1):** eine Verbindung `frappe` für alle Module, Stand der Instanz und ihrer Apps,
Prüfung, welche Apps die Erweiterungen brauchen; 24 Tests. Unterbau für Buchhaltung, KPI
(Insights), Automationen (Frappe) und CRM (Frappe CRM). Bleibt Beta, solange die Instanz nicht
aus der WebSuite heraus installiert und gewartet wird.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Installieren und Nachinstallieren** aus der Oberfläche (über Libre Workspace), mit Fortschritt | in 0.1 | ○ |
| **Updates der Instanz:** Fassung, verfügbare Updates, einspielen mit `bench migrate`, vorher Sicherung | 2 Tage | ○ |
| **Sicherung der Site** in die Sicherung des Servers, Rückspielen geprüft | 1½ Tage | ○ |
| **Überwachung:** Instanz in der [Gesundheit](../../../libreworkspace/index.md) (Worker, Scheduler, Fehlerprotokoll) | 1 Tag | ○ |
| **Benutzer abgleichen:** Konten der WebSuite als Frappe-Benutzer (OIDC), Rollen aus Gruppen | 2 Tage | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| Keine — welche Frappe-Apps nötig sind, sagen die Erweiterungen der anderen Module (`require_apps`) | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Repository `modulstack-frappe`** auf Forgejo, Image mit fester Fassung, Bau in einer Action | 1 Tag | ○ |
| **Tests gegen eine echte Instanz** (Docker) in der CI | 1 Tag | ○ |
| **Sicherheit:** Schlüssel nur in den Verbindungen des Core, nie im Browser; Review | ½ Tag | ○ |
| **Sprachen** de/en der Einstellungsseite | ¼ Tag | ○ |
| **Doku für Administratoren:** Installation, Update, Sicherung | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 2½ Wochen nach 0.2.

**Fertig, wenn** eine Frappe-Instanz aus der WebSuite installiert, aktualisiert und gesichert
wird und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
