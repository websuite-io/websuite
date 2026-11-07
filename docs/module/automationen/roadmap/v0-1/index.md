# Automationen 0.1 — n8n und die ersten Vorlagen

**Status:** ✅ fertig (21.10.2026): gegen ein nachgebautes und gegen ein echtes n8n 2.44 geprüft. Braucht Core 1.3 ([Ereignisse und Webhooks](../../../../roadmap/v1-3/ereignisse.md),
[Verbindungen](../../../../backend/verbindungen.md)) und [CRM 0.6](../../../crm/roadmap/v0-6/index.md)
(Ereignisse des CRM).

## Neu in dieser Version

- **Neu:** **Neue App Automationen:** Fertige Automationen für das CRM mit einem Klick hinzufügen, ein- und ausschalten, entfernen.
- **Neu:** **Läuft in n8n:** Automationen laufen in **n8n** auf Ihrem Server. „In n8n bearbeiten“ öffnet den Workflow dort.
- **Neu:** **Drei Vorlagen:** Neuen Lead begrüßen, Team benachrichtigen, wenn ein Lead Kunde wird, und eine Erinnerung für Leads, die seit 14 Tagen keinen Kontakt hatten.
- **Neu:** **n8n verbinden:** n8n verbinden Sie unter Automationen → Einstellungen.
- **Neu:** **Vorlagen mit fehlendem Zugang:** Braucht eine Vorlage in n8n noch einen Zugang (etwa für Mails), bleibt sie nach dem Hinzufügen aus – der Punkt ist gelb und sagt, was fehlt. Zugang in n8n eintragen, dann in der WebSuite einschalten.

| Punkt | Aufwand | Status |
|---|---|---|
| Modul `modules/automationen/` (App, nur Administratoren), Seite „Automationen“ mit eingeschalteten Automationen und Vorlagen | 1 Tag | ✅ |
| `public/`: `Provider`, `Template`, `register_provider` — das Modul kennt kein Programm | Stunden | ✅ |
| Erweiterung `n8n`: Verbindungsart `n8n` (Adresse, API-Schlüssel) mit Prüfung | ½ Tag | ✅ |
| Vorlagen lesen: `vorlage.json` und `workflow.json` je Ordner, gefiltert nach `needs` | ½ Tag | ✅ |
| Hinzufügen: Zugang zur WebSuite als Anmeldung „Header Auth“ in n8n (einmal), Platzhalter ersetzen, Workflow anlegen und einschalten, Abonnement im Core; scheitert das Abonnement, wird der Workflow wieder entfernt | 1½ Tage | ✅ |
| Ein/aus und Entfernen (Workflow in n8n und Abonnement im Core) | ½ Tag | ✅ |
| „In n8n bearbeiten“ öffnet den Workflow in n8n, neuer Tab | Stunden | ✅ |
| Drei Vorlagen für das CRM | 1 Tag | ✅ |
| Sprachen Deutsch und Englisch, auch Titel und Beschreibung der Vorlagen | Stunden | ✅ |
| Gegen ein echtes n8n prüfen (Docker), besonders die Knoten der Vorlagen | Stunden | ✅ n8n 2.44.5 |
| Fehlt in n8n ein Zugang (SMTP), bleibt die Automation aus statt zu scheitern; Grund im Tooltip, einschalten später | Stunden | ✅ |
| n8n als App im Katalog der [Apps](../../../../roadmap/v1-3/apps.md) (Docker-Vorlage); nach der Installation die Verbindung `n8n` anlegen | Punkt der Core-Roadmap | ○ |

**Fertig, wenn** ein Administrator im Katalog „Neuen Lead begrüßen“ hinzufügt, ein neuer Lead im
CRM die Mail auslöst und „Bearbeiten“ genau diesen Workflow in n8n öffnet.

✅ **Erledigt** (21.10.2026): `backend/providers.py`, `backend/api.py`, Tabelle
`automationen_automation`; Erweiterung `extensions/n8n/` mit `client.py` (REST von n8n),
`provider.py`, `api.py`, Vorlagen unter `vorlagen/crm/`; Oberfläche `AutomationsPage`,
`AutomationSettingsPage`, `N8nSettings`. Tests gegen ein nachgebautes n8n
(`extensions/n8n/backend/test_n8n.py`), das sich verhält wie n8n 2.x (Einschalten ohne Zugang
abgelehnt, Löschen nur ausgeschaltet, kurz 409 nach dem Ausschalten). Gegen ein echtes n8n 2.44.5
(Docker) mit Mailpit: alle drei Vorlagen eingespielt, nach dem SMTP-Zugang eingeschaltet, Mails
„Danke für Ihre Anfrage“ und „Neuer Kunde: Muster GmbH“ angekommen; die Zeitplan-Vorlage fand den
Lead über `/api/db` und schrieb die Notiz in die Chronik; Entfernen löscht in n8n. Siehe
[Geprüft mit n8n](../../index.md#geprüft-mit-n8n).
