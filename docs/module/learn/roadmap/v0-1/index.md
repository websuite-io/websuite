# Learn 0.1 — der MVP

**Status:** ✅ gebaut (11.11.2026, [Bauplan](bauplan.md)) – Beta. Braucht [Core 1.3.11](../../../../roadmap/v1-3-11/index.md) (Blockeditor,
Medien im Core; am 8.11.2026 aus 1.3.2 verschoben) und [Rollen und Gruppen](../../../../roadmap/v1-3/index.md#rollen-und-gruppen)
(✅). Gliederung (Akademie → Kurs → Modul → Lektion), Freigabe je Kurs und Medien im Core sind am 11.11.2026
entschieden ([Learn](../../index.md#gliederung)).

## Neu in dieser Version

- **Neu:** **Kurse in Akademien:** Inhalte gliedern sich in Akademie, Kurs, Modul und Lektion; Kurse, Module und Lektionen lassen sich durch Ziehen ordnen.
- **Neu:** **Lektionen im Blockeditor:** Lektionen schreiben Sie mit `/` oder der Blockpalette – mit Text, Listen, Hinweisen, Bildern, Videos und Dateien; gespeichert wird automatisch.
- **Neu:** **Freigabe je Kurs:** Ein Kurs wird für Gruppen freigegeben – zum Lernen oder zum Mitschreiben.
- **Neu:** **Lernen mit Fortschritt:** Lernende sehen nur veröffentlichte Lektionen, gehen von Lektion zu Lektion und haken sie ab.

### Backend

- **Neu:** **Learn-Modul:** `modules/learn/` mit `/api/learn/`, Recht `learn.author`, Medien über die Ablage des Core, Sicherung.

Wie es gebaut wurde: [Bauplan](bauplan.md) (Fassung 2 nach EGM-Prüfung).

| Punkt | Status |
|---|---|
| Modul `modules/learn/` (`kind: app`, Route `/learn`), `module.json` mit `permissions: ["db", "media"]` | ✅ |
| Tabellen `learn_academy`, `learn_course` (geteilt über `core.Share`), `learn_module`, `learn_lesson` und `learn_progress`, Reihenfolge am Server, Sicherungsbeitrag | ✅ |
| API unter `/api/learn/` (Baum, anlegen/ändern/löschen, Inhalt mit Revision, Fortschritt), Rechte an jedem Endpunkt | ✅ |
| **Manager:** Baum mit Suche, Ziehen zum Ordnen, Entwurf/veröffentlicht, Löschen mit Rückfrage (`AppSidebarLayout`) | ✅ |
| **Editor:** Lektion im Blockeditor des Core, automatisch speichern, Konflikt erkennen | ✅ |
| **Lektion lernen** nach dem [Wireframe](../../index.md#lektion-lernen): Inhalt links, Lektionen des Moduls rechts, voriges/nächstes Modul, am Handy darunter | ✅ |
| Abschließen und Fortschritt je Konto | ✅ |
| Rollen: Recht `learn.author`; Mitschreiben und Lernen über das Teilen des Kurses mit Gruppen | ✅ |
| Texte auf Deutsch und Englisch (`messages` in `register()`) | ✅ |
| Tests: Rechte, Reihenfolge, Inhalt übersteht Speichern und Laden, Konflikt, Lektionsnavigation | ✅ |

**Fertig, wenn** (Definition of Done aus dem Konzept):

- ein Autor die ganze Gliederung anlegt und Lektionen durch Ziehen ordnet;
- `/` und die Blockpalette dieselben gültigen Blöcke erzeugen;
- Video (hochgeladen), Bild und Datei im Editor und beim Lernen funktionieren – eingebettetes Video
  (YouTube, Vimeo) kommt mit Blockeditor Schritt 5 in Learn 0.2;
- der Inhalt ein Neuladen übersteht und Fehler und Konflikte beim Speichern verständlich
  gemeldet werden;
- Lernende nur Freigegebenes sehen und der Fortschritt je Konto gilt;
- die Designrichtlinie eingehalten ist und Desktop und Handy bedienbar sind.
