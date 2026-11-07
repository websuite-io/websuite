# Projekt 0.8 — Aufgaben, die jemandem gehören

**Status:** ✅ fertig (Beta) seit 29.10.2026 — aus [1.0](../v1-0/index.md) vorgezogen: Aufgaben mit
Zuständigem, Frist und Kommentaren, „Meine Aufgaben“, Board, Vorlagen, Verlauf und Papierkorb,
Benachrichtigungen, freigegebene Aufgaben im Portal. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md)
(Verlauf und Papierkorb, Meldungen an Konten, Suche, Hilfe-Verweis).

Gebaut unter der **Annahme, dass die WebSuite die Projekte führt** und ERPNext als Erweiterung dazukommt
— vom Nutzer noch zu bestätigen ([1.0](../v1-0/index.md)).

## Neu in dieser Version

- **Neu:** **Aufgaben mit Zuständigem und Frist:** Jede Aufgabe hat Status, Zuständigen aus dem Team, Beginn, Frist und Beschreibung – ein Klick auf den Titel öffnet sie.
- **Neu:** **Board:** Die Aufgaben eines Projekts als Spalten Offen, In Arbeit, Wartet, Erledigt; Karten zieht man in eine andere Spalte. Liste und Board wechseln oben an den Aufgaben.
- **Neu:** **Meine Aufgaben:** In der Seitenleiste alles, wofür Sie zuständig sind, über alle Projekte – überfällig, heute, nächste 7 Tage, später.
- **Neu:** **Kommentare:** An jeder Aufgabe, nur für das Team – Kunden sehen sie nie.
- **Neu:** **Vorlagen:** „Als Vorlage speichern“ macht aus einem Projekt eine Vorlage; ein neues Projekt bringt dann deren Meilensteine und Aufgaben mit, die Fristen ab seinem Beginn.
- **Neu:** **Benachrichtigungen:** Die Glocke meldet, wenn Ihnen eine Aufgabe zugeteilt wird, jemand sie kommentiert oder ihre Frist erreicht ist.
- **Neu:** **Verlauf und Papierkorb:** Wer hat was geändert – am Projekt und an jeder Aufgabe. Gelöschte Projekte und Aufgaben kommen aus dem Papierkorb zurück, ein Projekt mit allem, was dazugehört.
- **Neu:** **Im Portal nur, was freigegeben ist:** Meilensteine lassen sich ausblenden, Aufgaben einzeln zeigen – der Kunde sieht dann Titel, Status und Frist.
- **Neu:** **Suche:** Projekte und Aufgaben stehen in der Suche oben.
- **Neu:** **Hilfe:** Das „?“ oben führt zu „So geht’s“ für Projekte.
- **Geändert:** **Zuständig nur aus dem Team:** Zuständig und verantwortlich ist nur, wer zum Team des Unternehmens gehört – nie ein Kunde.

### Backend

- **Neu:** **Für Programme:** Spalten `status`, `start_date`, `portal_visible` an `projekte_tasks` (dazu `project_name`, `project_display_id`), `portal_visible` an `projekte_milestones`; Tabellen `projekte_task_comments` (nur lesbar) und `projekte_templates`; Endpunkte `/api/projekte/tasks/{id}/comments`, `/api/projekte/comments/{id}`, `/api/projekte/projects/{id}/template` und `…/save-template`.
- **Neu:** **MCP:** `projekte_update_task`, `projekte_my_tasks`, `projekte_comment_task`, `projekte_templates`; `projekte_create` mit `template_id`.
- **Geändert:** **Papierkorb:** Nummern, Projekt „Support“, Übernahme aus NocoDB und Sicherung sehen Gelöschtes (`all_objects`) – eine Nummer im Papierkorb bleibt vergeben, ein „Support“ im Papierkorb kommt zurück.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| **`stage`: beta** in `module.json` | ¼ Tag | ✅ Erledigt: 29.10.2026 |
| **Aufgaben richtig:** Status, Zuständiger (`companies.is_team_member` am Modell), Beginn, Frist, Beschreibung, Kommentare; „Meine Aufgaben“ | 2 Tage | ✅ Erledigt: 29.10.2026 — Anhänge an Aufgaben folgen in [1.0](../v1-0/index.md) |
| **Board** mit Ziehen, neben der Liste | 1 Tag | ✅ Erledigt: 29.10.2026 |
| **Vorlagen** aus einem Projekt, beim Anlegen wählbar, MCP | 1 Tag | ✅ Erledigt: 29.10.2026 — Bearbeiten der Einträge und Vorschlag je Produkt folgen |
| **Verlauf und Papierkorb** (Core 1.3.8) für Projekte, Meilensteine, Aufgaben | ½ Tag | ✅ Erledigt: 29.10.2026 |
| **Benachrichtigungen:** zugeteilt, kommentiert, fällig (Zeitplan `projekte.due`) | ½ Tag | ✅ Erledigt: 29.10.2026 — abschalten je Konto folgt |
| **Portal:** freigegebene Meilensteine und Aufgaben, nie Kommentare | ½ Tag | ✅ Erledigt: 29.10.2026 |
| **Suche** über alle Module (`register_search`), **Hilfe** (`help`, [So geht’s](../../hilfe.md)), **Demo** | ½ Tag | ✅ Erledigt: 29.10.2026 |
| **Tests:** 14 Backend (Rechte je Unternehmen, Portal-Konto, MCP, Papierkorb, Verlauf), 2 im Portal, 4 Vitest | ½ Tag | ✅ Erledigt: 29.10.2026 |
