# KI 0.3 — Im Kunden-Portal und Antwortentwürfe

**Status:** 🚧 in Arbeit (Beta). Gewünscht am 25.10.2026, gebaut am 27.10.2026. Braucht Core 1.3.2
und Kunden-Portal 0.4.1; die Grenze der Unternehmen kommt aus Core 1.3.5 (Stufe 3).

## Neu in dieser Version

- **Neu:** **Fragen im Portal:** „Fragen Sie uns“ im Kunden-Portal: Kunden fragen die KI unten rechts nach ihren Leistungen, Projekten, Rechnungen und Anliegen; die Antwort kommt nur aus den Daten, die der Zugang im Portal sieht, und aus den „Antworten für Kunden“ des Teams.
- **Neu:** **Anliegen aus der Antwort:** „Daraus ein Anliegen machen“: Frage und Antwort kommen vorbelegt in ein neues Anliegen — abgeschickt wird erst mit dem Klick des Kunden.
- **Neu:** **Antwortentwürfe der KI:** Antwortentwürfe der KI an Tickets: bei einem neuen Anliegen aus dem Portal liegt ein Vorschlag über dem Antwortfeld; das Team übernimmt ihn ins Antwortfeld oder verwirft ihn. Gesendet wird nur, was das Team selbst abschickt.
- **Neu:** **KI-Einstellungen im Portal:** Einstellungen „KI im Portal“ (CRM → Einstellungen → Kunden-Portal) mit Tageslimit je Zugang und je Organisation, und „Antwortvorschläge automatisch“ (Tickets → Einstellungen). Beides ab Werk aus.
- **Behoben:** **Vorschlag nur im eigenen Unternehmen:** Der Knopf „Vorschlag der KI“ an Tickets und Organisationen nimmt nur noch Tickets und Organisationen des eigenen Unternehmens.

## Wie es gebaut ist

- **Erweiterungen, nicht Module:** `kundenportal.ki` (Erweiterung des Kunden-Portals) und die
  Entwürfe in `tickets.ki`, beide mit `depends_on: ["ki"]`. Die KI bietet dafür in `ki/public`
  `stream_answer` (Strom für eine Seite), `complete` (Text für eine Aufgabe), `ai_ready`,
  `suggest_messages` und im Browser `ChatPanel`, `ChatSession` (mit eigenem Endpunkt) und
  `Markdown`. Das Portal kennt die KI nicht: es bietet den Platz `kundenportal.portal.assist`,
  `openNewRequest` und `register_portal_summary` an.
- **Was die KI im Portal sieht:** nur, was der Zugang auch auf den Seiten des Portals sieht —
  dieselben Funktionen und derselbe Filter (`PortalScope`): Anliegen mit öffentlichem Verlauf,
  Ansprechpartner, Leistungen und Projekte so weit freigegeben, Rechnungen nur mit Recht. Dazu der
  Text „Antworten für Kunden“. Interne Notizen, Zuteilung, Preise der Leistungen stehen nicht darin.
  Höchstens 12 000 Zeichen.
- **Keine Werkzeuge:** die KI im Portal liest nur; sie kann nichts anlegen, ändern oder
  weiterleiten. Ein Anliegen legt der Kunde selbst an. Die Anweisung an das Modell schreibt nur der
  Server; Rollen aus dem Browser zählen nur als `user`/`assistant`.
- **Anbieter:** im Portal und für Entwürfe immer der des Servers (die Verbindung der Art `ki`) —
  nie ein Zugang je Konto (Libre Workspace) für ein Kunden-Konto. Adresse, Schlüssel und Modell
  bleiben am Server.
- **Kosten und Bremse:** 5 Fragen je Minute und Zugang, Tageslimit je Zugang (Vorgabe 30) und je
  Organisation (Vorgabe 100), gezählt in der Datenbank (`AskCount`, nur die Zahl). Entwürfe: eine
  Aufgabe jede Minute, höchstens 5 je Lauf und 30 je Stunde.
- **Datenschutz:** Unterhaltungen im Portal werden nicht gespeichert, sie leben im Browser bis zum
  Neuladen. Entwürfe liegen am Ticket, nur für das Team mit Recht auf die Tickets und nur für
  Tickets seines Unternehmens; der Kunde sieht sie nie.
- **Ausgabe:** dieselbe Darstellung wie im Chat des Teams: kein rohes HTML, Bilder werden nie
  geladen (nur ihr Alt-Text), Links über `safeHref`. Entwürfe als reiner Text.
- **Aus heißt aus:** Router, Empfänger, Aufgabe und Beiträge tragen `kundenportal.ki` bzw.
  `tickets.ki`; abgeschaltet gibt es weder Knopf noch Endpunkt noch Lauf (Tests).

| Punkt | Aufwand | Status |
|---|---|---|
| KI: `stream_answer`, `complete`, `ai_ready`, `suggest_messages` in `ki/public`; `ChatPanel` und `ChatSession` mit eigenem Endpunkt, Leertext und Platzhalter | ½ Tag | ✅ |
| `kundenportal.ki`: Chat „Fragen Sie uns“, Kontext aus den Funktionen des Portals (`register_portal_summary` für Leistungen, Projekte, Rechnungen), Einstellungen nur für Admins | 1½ Tage | ✅ |
| Tageslimit je Zugang und je Organisation, Anbieter des Servers, ab Werk aus | ½ Tag | ✅ |
| „Daraus ein Anliegen machen“ (`openNewRequest`, vorbelegt, nur wer schreiben darf) | ¼ Tag | ✅ |
| `tickets.ki`: Entwürfe als Aufgabe bei neuem Anliegen eines Kunden, übernehmen oder verwerfen, Einstellung „automatisch“ | 1 Tag | ✅ |
| Grenze der Unternehmen für Vorschläge und Entwürfe (`team_ticket(user=…)`, `visible_organizations`) | ¼ Tag | ✅ |
| Tests: Isolation zweier Organisationen und zweier Unternehmen, Rechte je Zugang, Bremse, aus heißt aus | ½ Tag | ✅ |
| „Antworten für Kunden“ je Unternehmen, sobald Portal-Konten einem Unternehmen gehören (Core 1.3.5, Stufe 4) | ½ Tag | ○ |

Erledigt: 27.10.2026 — im Beta-Betrieb zu prüfen; offen bleibt das Wissen je Unternehmen.
