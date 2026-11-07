# Webseiten 0.1 — Übersicht und Status

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.3
([Zeitpläne für Module](../../../../roadmap/v1-3/index.md#zeitpläne-für-module),
[Verbindungen](../../../../backend/verbindungen.md)).

## Neu in dieser Version

- **Neu:** **Neue App Webseiten:** die App **Webseiten** — alle Seiten in einer Liste mit Status, Antwortzeit, Zertifikat, WordPress-Fassung und offenen Updates.
- **Neu:** **Detailseite je Seite:** je Seite eine Detailseite mit Verlauf der Erreichbarkeit, offenen Updates und „Jetzt prüfen“.
- **Neu:** **WordPress-Plugin:** das Plugin **„WebSuite für WordPress“** zum Herunterladen; es meldet Fassungen und Updates und gibt UTM-Parameter an Formulare weiter.
- **Neu:** **Widget fürs Dashboard:** Widget „Webseiten“ fürs Dashboard; ausgefallene Seiten und bald ablaufende Zertifikate melden sich beim Öffnen.

| Punkt | Status |
|---|---|
| Modul `modules/webseiten/` (Label `webseiten`, Berechtigung `network`), gemeinsame Tabellen | ✅ |
| Verbindungsart `wordpress` (Adresse, Benutzer, Anwendungspasswort) mit Prüfung | ✅ |
| Prüfung alle 15 Minuten: Erreichbarkeit, Antwortzeit, Zertifikat; täglich: Status aus dem Plugin | ✅ |
| Übersicht (Datentabelle) mit Status-Punkt, Detailseite, Widget fürs Dashboard | ✅ |
| Plugin **„WebSuite für WordPress“** (`modules/webseiten/wordpress/`, als ZIP zum Hochladen): Endpunkt `websuite/v1/status` (WordPress-, PHP-Fassung, offene Updates von Core, Plugins und Themes, Site Health), nur mit Anwendungspasswort eines Admins | ✅ |
| Im selben Plugin der Teil für die [Kampagnen](../../../kampagnen/roadmap/v0-1/index.md) (UTM und Besucher-Kennung ans OpnForm-Formular) — ein Plugin für beides, einschaltbar je Teil | 🚧 UTM ✅, Besucher-Kennung mit [0.2](../v0-2/index.md) |
| Meldung in der App (Toast und Punkt in der Übersicht), wenn eine Seite ausfällt oder das Zertifikat in 14 Tagen abläuft | ✅ |

**Fertig, wenn** alle WordPress-Seiten mit Status, Fassung und offenen Updates in einer Liste
stehen und eine ausgefallene Seite auffällt.

✅ **Erledigt** (19.10.2026):

- Modul `modules/webseiten/` (Label `webseiten`, Berechtigungen `db`, `network`), im Produkt
  `modulstack_app` eingeschaltet. Modelle `Website` (Stand an der Seite, damit die Übersicht eine
  Abfrage bleibt) und `WebsiteCheck` (Verlauf, 30 Tage).
- Prüfungen in `checks.py` als Aufgaben des Core: Erreichbarkeit parallel (acht zugleich),
  Weiterleitungen bis fünf, Zertifikat per TLS-Handschlag; WordPress über `wordpress.py`.
- Verbindungsart `wordpress` mit Prüfung gegen das Plugin. Plugin unter
  `modules/webseiten/wordpress/websuite/`, ausgeliefert als ZIP über `/api/webseiten/plugin.zip`.
- Übersicht, Detailseite, Widget; Meldung als Toast einmal je Sitzung.
- **Offen geblieben:** die **Besucher-Kennung** für Umami gehört zu den Besucherzahlen und kommt
  mit [0.2](../v0-2/index.md); eine Meldung per Mail mit [0.3](../v0-3/index.md).
- Tests: `backend/test_webseiten.py` (erfundenes Netz über `httpx.MockTransport`),
  `frontend/lib/status.test.ts`. Das PHP des Plugins ist noch nicht gegen ein echtes WordPress
  geprüft.
