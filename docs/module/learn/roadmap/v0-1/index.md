# Learn 0.1 — der MVP

**Status:** ○ geplant. Braucht [Core 1.3.2](../../../../roadmap/v1-3-2/index.md) (Blockeditor,
Medien im Core) und [Rollen und Gruppen](../../../../roadmap/v1-3/index.md#rollen-und-gruppen)
(✅). Vorher müssen die [offenen Fragen](../../index.md#offen) zur Gliederung beantwortet sein.

| Punkt | Status |
|---|---|
| Modul `modules/learn/` (`kind: app`, Route `/learn`), `module.json` mit `permissions: ["db", "media"]` | ○ |
| Tabellen der vier Stufen und `learn_progress`, Positionen eindeutig, Sicherungsbeitrag | ○ |
| API unter `/api/learn/` (Baum, anlegen/ändern/löschen, Inhalt mit Revision, Fortschritt), Rechte an jedem Endpunkt | ○ |
| **Manager:** Baum mit Suche, Ziehen zum Ordnen, Entwurf/veröffentlicht, Löschen mit Rückfrage (`AppSidebarLayout`) | ○ |
| **Editor:** Lektion im Blockeditor des Core, automatisch speichern, Konflikt erkennen | ○ |
| **Lektion lernen** nach dem [Wireframe](../../index.md#lektion-lernen): Inhalt links, Lektionen der Sektion rechts, vorherige/nächste Sektion, am Handy darunter | ○ |
| Abschließen und Fortschritt je Konto | ○ |
| Rollen: Admin (`is_staff`), Autor und Lernender als Gruppen | ○ |
| Texte auf Deutsch und Englisch (`messages` in `register()`) | ○ |
| Tests: Rechte, Reihenfolge, Inhalt übersteht Speichern und Laden, Konflikt, Lektionsnavigation | ○ |

**Fertig, wenn** (Definition of Done aus dem Konzept):

- ein Autor die ganze Gliederung anlegt und Lektionen durch Ziehen ordnet;
- `/` und die Blockpalette dieselben gültigen Blöcke erzeugen;
- Video (hochgeladen oder eingebettet), Bild und Datei im Editor und beim Lernen
  funktionieren;
- der Inhalt ein Neuladen übersteht und Fehler und Konflikte beim Speichern verständlich
  gemeldet werden;
- Lernende nur Freigegebenes sehen und der Fortschritt je Konto gilt;
- die Designrichtlinie eingehalten ist und Desktop und Handy bedienbar sind.
