# Projekt 0.9 — Anhänge, Vorlagen bearbeiten, Import

**Status:** ✅ fertig (Beta) seit 30.10.2026 — der Rest aus [1.0](../v1-0/index.md), soweit er ohne
Entscheidung und ohne Server geht. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Import,
Verlauf, Papierkorb). Gebaut weiter unter der **Annahme, dass die WebSuite die Projekte führt** — vom
Nutzer noch zu bestätigen ([1.0](../v1-0/index.md)).

## Neu in dieser Version

- **Neu:** **Anhänge an Aufgaben:** Dateien bis 20 MB an jeder Aufgabe – Bilder und PDF öffnen im Browser, alles andere wird heruntergeladen. Entfernen kann, wer die Datei angehängt hat.
- **Neu:** **Dateien fürs Portal einzeln freigeben:** Anhänge einer Aufgabe im Portal bleiben intern; der Kunde sieht nur Dateien, die Sie mit dem Augen-Symbol eigens freigeben.
- **Neu:** **Vorlagen bearbeiten:** Meilensteine und Aufgaben einer Vorlage anlegen, umbenennen, verschieben und entfernen – und eine Vorlage ganz neu anlegen.
- **Neu:** **Vorlage je Produkt:** Gehört eine Vorlage zu einem Produkt aus den Leistungen, ist sie beim Anlegen eines Projekts mit diesem Produkt schon gewählt.
- **Neu:** **Benachrichtigungen wählen:** Auf „Meine Aufgaben“ schaltet das Glocken-Symbol ab, was Sie nicht gemeldet haben wollen – zugeteilt, kommentiert, fällig.
- **Neu:** **Aufgaben importieren:** Aufgaben aus CSV oder Excel in bestehende Projekte, mit Probe und Bericht je Zeile; fehlende Meilensteine entstehen dabei.
- **Geändert:** **Frist vor dem Beginn:** Das Formular der Aufgabe sagt es gleich und speichert so nicht.

### Backend

- **Neu:** **Für Programme:** Tabelle `projekte_task_attachments` (nur lesbar); Endpunkte `GET|POST /api/projekte/tasks/{id}/attachments`, `GET|PATCH|DELETE /api/projekte/attachments/{id}`, `GET|PUT /api/projekte/notifications`; Import `projekte.tasks` über `/api/imports`.
- **Neu:** **Portal:** `GET /api/portal/projects/{id}/attachments/{id}` (Erweiterung `kundenportal.projekte`) – nur freigegebene Anhänge freigegebener Aufgaben, gebremst wie andere Downloads.
- **Geändert:** **Vorlagen:** `product_id` muss es geben (wie am Projekt), und nur mit `projekte.leistungen`; Sicherung nimmt die Anhänge mit (Typ aus dem Inhalt).

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| **Anhänge an Aufgaben:** Typ am Inhalt, `nosniff`/`sandbox`, `upload_limit`, 20 MB je Datei, 20 je Aufgabe; Papierkorb, Sicherung | 1 Tag | ✅ Erledigt: 30.10.2026 |
| **Anhänge im Portal:** nur mit Schalter je Anhang an einer freigegebenen Aufgabe (entschieden: sonst intern) | ½ Tag | ✅ Erledigt: 30.10.2026 |
| **Nextcloud-Projektordner** für Anhänge über den WebDAV-Client des Core | — | ○ weggelassen: einen Projektordner gibt es erst mit `projekte.nextcloud` ([0.7](../v0-7/index.md)); dann dort |
| **Vorlagen bearbeiten:** Einträge anlegen, ändern, sortieren, löschen; neue Vorlage | ½ Tag | ✅ Erledigt: 30.10.2026 |
| **Vorschlag je Produkt:** Produkt an der Vorlage über `projekte.leistungen` (Platz `projekte.template.product`), Vorschlag beim Anlegen | ¼ Tag | ✅ Erledigt: 30.10.2026 |
| **Glocke je Konto abschaltbar** (wie Tickets 0.6) | ¼ Tag | ✅ Erledigt: 30.10.2026 |
| **Import der Aufgaben** (`register_import`): Projekt nur mit Schreibrecht, zuständig nur aus dem Team des Unternehmens des Projekts | ½ Tag | ✅ Erledigt: 30.10.2026 |
| **Tests:** 10 Backend (`test_anhaenge_import.py`), 1 im Portal, 11 Vitest (Formulare Aufgabe und Vorlage, Vorschlag) | ½ Tag | ✅ Erledigt: 30.10.2026 |
| **Eigenes Sicherheits-Review** der neuen Wege | ¼ Tag | ✅ Erledigt: 30.10.2026 — ohne Fund; Sicherheits-Review bleibt für [1.0](../v1-0/index.md) |
