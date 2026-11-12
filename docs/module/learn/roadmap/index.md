# Roadmap: Learn

**Aktuelle Version:** v0.1.0 (Beta)

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in der [Roadmap von modulstack.app](../../../roadmap/index.md).

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| 0.7 | Weitere Quellen ([Wissen](../wissen.md)): AFFiNE, Wiki.js, Outline nach Prüfung; Schreiben in Quellen, wo sie es anbieten | 1.3.11 | ○ geplant |
| 0.6 | Wissen aus Fragen: Lektion oder Artikel aus einem Thema der Tickets ([Fragen im Team](../../tickets/roadmap/v1-0/wissen.md)); `learn.forgejo`; Artikel ↔ Lektion | 0.2, Tickets 1.0 | ○ geplant |
| 0.5 | Zertifikate, Aufgaben mit Bewertung durch Prüfer, Vorlagen, Versionshistorie, Veröffentlichen zu einem Zeitpunkt | 1.3.11 | ○ geplant |
| 0.4 | Quiz als eigener Block, Zuweisung an Gruppen, Pflichtreihenfolge, Lernstatistik; Lektionen für das [Onboarding je Modul](../../../roadmap/v1-3-8/onboarding.md#verknüpfung-mit-learn) (Anbieter in `public/`, Kurs „Erste Schritte“ mit den Schritten als Aufgaben) | 1.3.11, 1.3.8 | ○ geplant |
| [0.3](v0-3/index.md) | Quellen und semantische Suche ([Wissen](../wissen.md)): Nextcloud, ERPNext, Helpdesk, Rechte je Dokument, Vektoren über die KI-Verbindung | [1.3.11](../../../roadmap/v1-3-11/index.md) | ○ geplant |
| [0.2](v0-2/index.md) | **Wissen** ([Konzept](../wissen.md)): Artikel, Seite „Wissen“, Volltext, Suche in ⌘K, Werkzeuge für KI und MCP, erste Quelle BookStack | [1.3.11](../../../roadmap/v1-3-11/index.md) | ○ geplant |
| [0.1](v0-1/index.md) | Der MVP: Gliederung verwalten, Lektionen im Blockeditor schreiben, Lektion lernen mit Fortschritt | [1.3.11](../../../roadmap/v1-3-11/index.md) (Blockeditor, Medien) | ✅ gebaut (Beta) |

✅ fertig · 🚧 in Arbeit · ○ geplant

Die Phasen aus dem Konzept: **0 Bestandsaufnahme** ist mit
[Wie es zu modulstack.app passt](../index.md#wie-es-zu-modulstackapp-passt) erledigt. **1 Spike**
(der Editor) gehört dem Core ([Blockeditor](../../../roadmap/v1-3-2/blockeditor.md)). **2 MVP**
ist Learn 0.1. **3 Erweiterungen** sind 0.4 und 0.5. Wissen (Wissensdatenbank, Quellen, KI) kam am 8.11.2026 dazu und ist 0.2, 0.3, 0.6 und 0.7.

## Entscheidung vom 8.11.2026

Learn wird **„Wissen und Lernen“**: die Wissensdatenbank der WebSuite – eigene Artikel und angebundene Quellen, für Menschen, KI-Chat und MCP – gehört zu Learn, kein eigenes Modul ([Wissen in Learn](../wissen.md)). Sie kommt vor Quiz und Zertifikaten.

## Entscheidung vom 6.11.2026

Learn wird ein **eigenes Modul**; [Frappe Learning](frappe-learning.md) ist die Vorlage für Funktionen und Datenmodell, es wird kein Code übernommen. Der Vergleich steht auf der Seite, welche Funktionen in welche Version kommen.

## Entscheidung vom 11.11.2026

Gliederung **Akademie → Kurs → Modul → Lektion**, **Freigabe je Kurs** über das Teilen mit Gruppen des Core,
**Medien im Core** zuerst ([Learn](../index.md#gliederung), [Bauplan 0.1](v0-1/bauplan.md)). Offen bleiben die
Anbieter für Einbettungen ([Offen](../index.md#offen)).

**Erweiterungen:** 0.1 hat keine; später werden Quiz, Zertifikate, Statistik, der Import aus Frappe und je
Wissensquelle eine Erweiterung (`modules/learn/extensions/<name>/`) – siehe [Bauplan 0.1](v0-1/bauplan.md#erweiterungen).
