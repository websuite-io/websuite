# Rechte normaler Benutzer vor dem Veröffentlichen

**Stand:** Plan vom 20. Oktober 2026. Gehört zu [Core 1.3](index.md). **Muss erledigt sein, bevor
die WebSuite öffentlich wird** oder andere als Administratoren ein Konto bekommen.

**Vorgabe (20.10.2026):** Normale Benutzer kommen an das Modul **Server** gar nicht heran, ändern
**keine Verbindungen** zu Diensten (NocoDB, Nextcloud, Frappe, ERPNext, Libre Workspace, Umami,
WordPress …) und **keine Einstellungen** des Systems oder der Module. Sicherungen sehen nur
Administratoren ([Sicherungen](../../module/libreworkspace/roadmap/v0-4/sicherungen.md)).

## Wie die Rechte heute geprüft werden

- **Freigabe je Modul** (`core/backend/platform/module_gate.py`): sperrt `/api/<modul>` und
  `/api/db/<tabelle>` für Gruppen ohne Freigabe. **Ohne Eintrag in `module_access.json` ist ein
  Modul für alle offen**, eine Stufe „nur Administratoren“ gibt es nicht.
- **Admin-Prüfung je Endpunkt** (`require_admin`, `is_staff`): einzeln, keine zentrale Liste.
- **Portal-Konten** (`portal_gate.py`): feste Liste, alles andere 403 — in Ordnung.
- **`/api/db`:** eigene Zeilen; gemeinsame Tabellen (CRM, Tickets, Projekte, Webseiten,
  Kampagnen) liest und schreibt jeder Angemeldete.

Schon richtig nur für Administratoren: Verbindungen anlegen, ändern, testen, löschen; Module
verwalten und installieren; Gruppen und Konten; Lizenz; Marke und Design; alle Einstellungen
der Fachmodule (NocoDB, Frappe CRM, Helpdesk, Deck, ERPNext, Kampagnen, Fußzeile, Portal-Zugänge);
jede Änderung über das Modul Server. SMTP gibt es nur als Umgebungsvariable.

## Funde

| Fund | Was ein normaler Benutzer heute kann | Stelle | Schwere |
|---|---|---|---|
| Modul Server offen | sieht die App und liest Zustand des Servers: CPU, RAM, Platten, alle installierten Apps; stößt den Katalogaufbau an (~18 s) | `modules/libreworkspace/backend/api.py:102-191` | hoch |
| keine Stufe „nur Administratoren“ | jedes Modul ist ohne Freigabe-Eintrag für alle offen | `core/backend/registry/access.py:111-116` | hoch |
| Verbindungen lesen | Liste aller Verbindungen mit Adresse, Optionen (z. B. Benutzername), letztem Testergebnis — ohne Geheimnis | `core/backend/platform/connections_api.py:99-101` | mittel |
| Verbindungen nutzen (Webseiten) | einer Seite jede WordPress- oder Umami-Verbindung zuordnen, Statistiken jeder Umami-Verbindung lesen | `modules/webseiten/backend/tables.py:29-35`, `api.py:50-106` | mittel |
| Server ruft beliebige Adressen ab (SSRF) | Prüfung einer Webseite und `probe?url=` folgen jeder Adresse, auch internen (`127.0.0.1`, `192.168.…`) | `modules/webseiten/backend/api.py:38-47`, `:119-123`; `core/backend/outbound/` | mittel |
| NocoDB-Einstellung lesen | Verbindungs-ID, Base, Zuordnung, Intervall (ohne Token) | `modules/crm/backend/api.py:78-80`, `:178-180` | niedrig |
| Kacheln des Servers | `/api/apps` liefert sie auch bei gesperrtem Modul — **gewollt**: es sind die Apps von Libre Workspace (Nextcloud …), gefiltert nach dessen Gruppen | `core/backend/platform/apps_api.py:53-57` | keine |
| Konto-Import | schreibt Zeilen, die sonst nur lesbar sind, bei CRM und Tickets mit fremdem Urheber | `modules/*/backend/backup_io.py` | niedrig |
| Rechnungen aus ERPNext | liest Rechnungen und PDFs aller Kunden, stößt Abgleich an | `modules/erpnext/backend/api.py:72-131` | zu entscheiden |
| Schlüssel eines Admins | erreicht auch Verbindungen, Marke und die ganze Verwaltung des Servers (läuft als root) | `core/backend/platform/access.py:36` | mittel |

## Punkte

| Punkt | Status |
|---|---|
| Stufe **„nur Administratoren“** je Modul: `"access": "admin"` in `module.json` als Vorgabe, in Einstellungen → Module änderbar (Alle / Nur Administratoren / Bestimmte Gruppen). Modul Server von Haus aus so; die App-Kacheln von Libre Workspace samt Symbolen (`everyone=True`) bleiben für alle | ✅ |
| Verbindungen: normale Benutzer sehen nur Name und Art (für Auswahlfelder), keine Adresse, Optionen, Testergebnisse | ✅ |
| Webseiten: Verbindung zuordnen und Umami-Statistiken nur mit Recht (`webseiten.connect`, `webseiten.analytics`, vergeben unter Einstellungen → Gruppen) | ✅ |
| Ausgehende Abrufe mit Adressen von Benutzern: keine internen Ziele (Loopback, privat, Link-local), auch nicht nach Weiterleitung – `public_only=True` / `check_public` im ausgehenden Client, genutzt von Webseiten-Prüfung, Zertifikat und WordPress-Probe; erlauben mit `MODULSTACK_OUTBOUND_ALLOW_PRIVATE=1`. DNS-Rebinding (Name löst beim Abruf anders auf als beim Prüfen) ist noch offen | ✅ |
| NocoDB-Einstellung lesen nur für Administratoren | ✅ |
| Konto-Import: Urheber immer das importierende Konto, nur-lesbare Tabellen nicht schreiben | ✅ |
| Schlüssel: Verwaltung des Servers, Verbindungen, Gruppen und Rechte nur mit Sitzung, nicht mit Schlüssel (`SESSION_ONLY` in `platform/access.py`; Marke bleibt) | ✅ |
| ERPNext-Rechnungen: nur mit Recht `erpnext.invoices` (Einstellungen → Gruppen) | ✅ |
| Test je Fund: ein normales Konto bekommt 403 bzw. sieht nichts; dazu ein Test, der jeden neuen Endpunkt ohne Rechteprüfung meldet | ✅ |
| Durchgang in der Oberfläche als normales Konto: Seiten, Menüs, Einstellungen — Bildschirmfotos | ✅ |

Erledigt (22.10.2026): Durchgang als normales Konto — 32 Seiten (Übersicht, alle Reiter der
Einstellungen, jede Seite jedes Moduls) bei 1280 px hell und 390 px dunkel, mit Playwright. Server
und Automationen zeigen „nicht freigegeben“, ihre Kacheln fehlen; Verbindungen, Gruppen, die
Einstellungen von ERPNext und die Formulare der Kampagnen liefern 403 und zeigen nichts; im CRM nur
die eigenen Einstellungen; keine Fehler im Browser. Behoben: die Schalter der Erweiterungen unter
Module und Apps sahen bedienbar aus (der Server lehnte ab) — jetzt gesperrt wie die der Module; die
Aufgaben in der Kopfzeile fragten auch ohne Adminrecht beim Modul Server an; auf dem Handy liefen
die Zeilen der Erweiterungen über den Rand. Offen bleibt aus dem Plan nur das DNS-Rebinding bei
ausgehenden Abrufen.

Erledigt (22.10.2026): Vertrag für normale Konten — `test_security_contract.py` ruft jeden
Endpunkt als Konto ohne Adminrecht und ohne Rechte auf (ohne Netz); was nicht mit 401/403
antwortet, steht mit Grund in `TEAM` (60 Einträge: eigene Daten, Fachdaten, Lesen für die
Oberfläche, oder Ninja prüft die Eingabe vor dem `require_admin` der View). Ein neuer Endpunkt ohne
Prüfung lässt den Test scheitern, ein Eintrag, der inzwischen 403 liefert, ebenso. Dabei
nachgeschärft: die Aufträge des Installers (`/api/modules/jobs/*`, mit Fehlertexten) nur für
Administratoren.

Erledigt (22.10.2026): Konto-Import — `restorable()` in `platform/backup.py` wirkt vor jedem
Beitrag eines Moduls: ohne Adminrecht fallen Tabellen mit `read_only` weg (Chronik und Anhänge der
Tickets, Herkunft der Leads, Prüfungen der Webseiten; gemeldet als „Nur lesbar, nicht
eingespielt“), und `user_id` ist in jeder Zeile das importierende Konto. Vorher übernahmen
Webseiten und Projekte den Urheber aus der Datei, Kampagnen und Tickets schrieben nur lesbare
Tabellen. Ein Administrator stellt die Datei weiter vollständig her. Tests:
`platform/test_backup_restorable.py`, `test_backup_rights.py` in Webseiten, Projekte, Kampagnen.

Erledigt (20.10.2026): Stufe „nur Administratoren“ (`registry/access.py`, `module_gate.py`,
`ModuleAccessDialog.svelte`), Tests in `platform/test_module_access.py`,
`modules/libreworkspace/backend/test_api.py`, `api/moduleAccess.test.ts`.

**Fertig, wenn** ein normales Konto das Modul Server nicht sieht und seine Adressen 403 liefern,
es keine Verbindung und keine Einstellung lesen oder ändern kann, und ein Test das für jeden
Endpunkt festhält.
