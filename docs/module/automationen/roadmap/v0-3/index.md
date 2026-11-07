# Automationen 0.3 — eigene Regeln, n8n auf dem Server, Activepieces

**Status:** 🚧 Beta (21.10.2026). Gewünscht am 21.10.2026. Braucht Core 1.3
([Ereignisse und Webhooks](../../../../roadmap/v1-3/ereignisse.md): Empfänger im Prozess,
`app_id` der Server-Apps) und die Werkzeuge der Module ([Schnittstellen](../../../../backend/schnittstellen.md#mcp)).

## Neu in dieser Version

- **Neu:** **Regeln ohne n8n:** Regeln – einfache Automationen ohne n8n, als Formular: *Wenn* etwas geschieht (oder werktags um 8 Uhr), *falls* Bedingungen gelten, *dann* eine Mail, ein Webhook oder eine Aktion eines Moduls, etwa „Notiz eintragen“ oder „Ticket kommentieren“.
- **Neu:** **Platzhalter in Texten:** Platzhalter wie `{title}` oder `{contact_email}` in Texten und Feldern; welche es gibt, zeigt das ⓘ.
- **Neu:** **Regeln ausprobieren:** „Jetzt ausführen“ probiert eine Regel mit Beispieldaten aus; die Läufe stehen mit Ergebnis oder Fehler daneben.
- **Neu:** **n8n wird gefunden:** Läuft n8n schon auf Ihrem Server (Libre Workspace), finden die Einstellungen es und tragen die Adresse ein – nur noch der API-Schlüssel fehlt. Sonst verbinden Sie ein externes n8n.
- **Neu:** **n8n und Activepieces installieren:** n8n und Activepieces lassen sich unter Automationen → Einstellungen auf dem eigenen Server installieren (über Libre Workspace) und mit einem Klick einrichten – E-Mail und Passwort eingeben, die WebSuite legt das Konto an und verbindet sich.
- **Neu:** **Automationen in Activepieces:** Automationen laufen jetzt auch in Activepieces: unter Automationen → Einstellungen eine Verbindung mit Adresse, E-Mail und Passwort wählen, dann stehen dieselben Vorlagen für Activepieces im Katalog. Fehlt im Flow noch die SMTP-Verbindung, sagt die WebSuite, in welchem Schritt.

| Punkt | Aufwand | Status |
|---|---|---|
| Core: Ereignisse im eigenen Prozess empfangen (`register_event_handler`) | Stunden | ✅ |
| Tabellen `automationen_rule`, `automationen_rulerun`; Empfänger reiht ein, Aufgabe `automationen.rules` führt aus (jede Minute) | 1 Tag | ✅ |
| Bedingungen: ist, ist nicht, enthält, ist leer, ist nicht leer — alle müssen gelten | Stunden | ✅ |
| Aktionen: Mail (Mail-Einstellungen des Servers), Webhook, Werkzeug eines Moduls (die MCP-Werkzeuge mit `writes`, mit den Rechten dessen, der die Regel angelegt hat) | 1 Tag | ✅ |
| Zeitplan: Uhrzeit und Wochentage, Europe/Berlin, einmal je Tag | Stunden | ✅ |
| Oberfläche: Abschnitt „Regeln“, Dialog Wenn/Falls/Dann, Läufe, „Jetzt ausführen“ mit Rückfrage | 1 Tag | ✅ |
| Core: `app_id` der Server-Apps (Libre Workspace liefert sie); Erweiterung n8n findet n8n auf dem Server, „Verbinden“ mit eingetragener Adresse, „n8n installieren“ über den Store | ½ Tag | ✅ |
| Erweiterung Activepieces (`extensions/activepieces/`): Verbindungsart (Adresse, E-Mail, Passwort), Flows über die REST-API einspielen, schalten, aktualisieren, entfernen, Läufe; Zugang zur WebSuite als verschlüsselte Verbindung dort; die fünf Vorlagen als `flow.json` — siehe [Activepieces](../../index.md#activepieces) | 1 Tag | ✅ |
| n8n und Activepieces installieren und einrichten: App-Vorlagen (`app/docker-compose.yml`), Installer Libre Workspace, „Einrichten“ legt das erste Konto an und verbindet — siehe [Installieren](../../index.md#n8n-und-activepieces-installieren) | 1 Tag | ✅ |

**Fertig, wenn** ein Administrator im Formular „Wenn Lead angelegt, falls Status ist lead, dann
Notiz eintragen“ anlegt und ein neuer Lead die Notiz bekommt.

✅ **Erledigt** (21.10.2026): `backend/rules.py`, `backend/rules_api.py` (`/api/automationen/rules`),
Oberfläche `RuleDialog`, `RuleRunsDialog`; n8n `api.py` (`/found`). Tests in
`backend/test_rules.py` (Prüfen, Bedingungen, Mail, Werkzeug mit `acting_as`, Webhook, Zeitplan,
API). Im laufenden Server geprüft: genau diese Regel im Browser angelegt, Probe-Lead angelegt,
`run_schedules` hat die Notiz „Neuer Lead: …“ geschrieben, als Konto des Anlegers.

✅ **Erledigt** (24.10.2026): Erweiterung Activepieces — `backend/client.py`, `provider.py`, `api.py`
(`/api/automationen/activepieces/settings`), `ActivepiecesSettings.svelte`, Vorlagen unter
`vorlagen/`. Tests in `backend/test_activepieces.py` gegen ein nachgebautes Activepieces; einmal
gegen Activepieces 0.82.0 im Container mit Mailpit geprüft (Ereignis → Webhook → Mail, Updates,
Entfernen).

**Offen:** Die Felder einer Aktion heissen, wie das Modul sie im Werkzeug nennt (`lead_id`,
`summary`); Felder mit fester Auswahl sind Auswahllisten. Eigene Beschriftungen bräuchten Texte
je Werkzeug in den Modulen.
