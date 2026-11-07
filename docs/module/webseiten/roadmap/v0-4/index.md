# Webseiten 0.4 — Vorlagen für neue Seiten

**Status:** 🚧 in Arbeit. Gewünscht am 19.10.2026. Braucht Core 1.3 (Verbindungen).

Eine neue WordPress-Seite anmelden, eine **Vorlage** wählen — und die WebSuite installiert die
Plugins, aktiviert sie und richtet sie ein. Eine Vorlage („Standard-Kundenseite“) ist eine Liste
von Plugins samt ihren Einstellungen. Gebaut wird sie aus einer Seite, die schon fertig
eingerichtet ist.

## Warum über das eigene Plugin

WordPress kann über seine REST-API (`/wp/v2/plugins`, seit 5.5) Plugins auflisten,
installieren, aktivieren und löschen — aber **nur aus dem Verzeichnis von wordpress.org**, und
an die **Einstellungen der Plugins** kommt sie fast nie heran: Plugins legen sie in `wp_options`
oder in eigenen Tabellen ab, und die API gibt nur frei, was ein Plugin dafür anmeldet.

Das Plugin „WebSuite für WordPress“ (`modules/webseiten/wordpress/websuite/`) ist schon auf
jeder angebundenen Seite und meldet heute den Status. Es bekommt drei Teile dazu:

| Endpunkt | Was |
|---|---|
| `GET /wp-json/websuite/v1/plugins` | Plugins mit Version und Zustand, dazu die Einstellungen der Plugins, die es kennt |
| `POST /wp-json/websuite/v1/plugins` | Plugin installieren — aus wordpress.org (Kurzname) oder als ZIP von einer Adresse (Premium-Plugins); aktivieren |
| `PUT /wp-json/websuite/v1/settings` | Einstellungen der Plugins setzen, die es kennt |

Wie bei `/status`: nur für Administratoren, angemeldet mit dem Anwendungspasswort der
Verbindung, einzeln einschaltbar unter Einstellungen → WebSuite (Vorgabe: aus).

## Steckbrief je Plugin

Das Plugin liest und schreibt **keine beliebigen Optionen**, sondern nur, was ein Steckbrief
nennt: welche Optionen (oder Tabellen) zu einem Plugin gehören und welche davon zur Seite
gehören, also nicht mitkopiert werden. Ein Steckbrief ist wenige Zeilen, etwa:

```json
{
  "plugin": "wordfence",
  "options": ["wordfence_*"],
  "per_site": ["wordfence_licenseKey", "wordfence_alertEmails"]
}
```

Die Steckbriefe liegen im Modul (`modules/webseiten/wordpress/steckbriefe/`) und gehen mit der
Anfrage an das Plugin — so braucht ein neues Plugin in der Vorlage kein neues WordPress-Plugin.
Ohne Steckbrief wird ein Plugin installiert und aktiviert, aber nicht eingerichtet.

**Was zur Seite gehört, geht nie in die Vorlage:** Adressen, API- und Lizenzschlüssel,
Mail-Zugänge, Kennungen von Analytics. Was eine Seite davon braucht, fragt die WebSuite beim
Anwenden ab — oder lässt es leer.

## Ablauf

1. **Vorlage übernehmen:** Auf einer eingerichteten Seite „Als Vorlage übernehmen“. Die
   WebSuite liest Plugins und Einstellungen und zeigt, was in die Vorlage geht; seitenbezogene
   Werte sind schon herausgenommen.
2. **Neue Seite anmelden:** Adresse, Benutzer, Anwendungspasswort (die Verbindung `wordpress`
   wie heute), dazu eine Vorlage. Die WebSuite zeigt, was sie tun wird — installieren,
   aktivieren, einrichten — und fragt nach.
3. **Anwenden** als Aufgabe mit Schritten je Plugin, mit Meldung, was geklappt hat und was nicht.
4. **Abweichungen:** Auf der Seite einer Webseite steht, wo sie von ihrer Vorlage abweicht
   („Caching aus“), mit einem Knopf zum Angleichen.

## Punkte

| Punkt | Status |
|---|---|
| Knopf „Plugin installieren“ beim Anlegen einer WordPress-Seite, halbautomatisch | ✅ |
| Plugin: `GET/POST /plugins`, `PUT /settings`, nur mit Steckbrief, einschaltbar | ○ |
| Steckbriefe für die Plugins, die wir standardmäßig nutzen | ○ |
| Vorlagen im Modul: anlegen aus einer Seite, ansehen, bearbeiten, löschen (eigene Tabelle, in der Sicherung) | ○ |
| Vorlage auf eine Seite anwenden — mit Rückfrage, als Aufgabe mit Schritten | ○ |
| Abweichungen von der Vorlage anzeigen und angleichen | ○ |
| Premium-Plugins als ZIP: Adresse in der Vorlage, Prüfsumme, Lizenz je Seite abfragen | ○ |

## Entscheidungen, die noch fallen müssen

- **Welche Plugins** kommen in die erste Vorlage? Für jedes braucht es einen Steckbrief — wo es
  seine Einstellungen ablegt und was davon zur Seite gehört.
- ~~**Das erste Mal**~~ — entschieden am 19.10.2026: halbautomatisch, siehe unten.
- **Woher die ZIPs** der Premium-Plugins kommen: eine Adresse beim Anbieter (mit Lizenz) oder
  hochgeladen in die WebSuite.
- **Premium-Lizenzen** lassen sich oft nur je Seite aktivieren; wo der Anbieter es per API oder
  Konstante (`wp-config.php`) erlaubt, kann die WebSuite es übernehmen, sonst bleibt es ein
  Hinweis.

## Erledigt: Knopf „Plugin installieren“

Erledigt: 19.10.2026. Unser Plugin steht nicht auf wordpress.org, und über die API installiert
WordPress nur Plugins von dort. Darum geht das erste Mal halbautomatisch:

- **Erkennen:** `GET /api/webseiten/probe?url=…` (`probe` in `backend/wordpress.py`) holt ohne
  Anmeldung den REST-Index von WordPress, nur `namespaces` und `url` (`_fields`). Steht dort
  `wp/v2`, ist es WordPress; steht dort `websuite/v1`, ist unser Plugin aktiv. `url` gibt die
  Adresse von wp-admin, auch wenn WordPress in einem Unterordner liegt. Ohne schöne Permalinks
  geht es über `?rest_route=/`.
- **Knopf** (`components/PluginInstall.svelte`): im Dialog „Seite hinzufügen“, sobald unter der
  Adresse WordPress antwortet, und auf der Seite, solange keine Verbindung gewählt ist oder das
  Plugin fehlt. Er lädt die ZIP herunter und öffnet `wp-admin/plugin-install.php?tab=upload`.
  Danach fragt die WebSuite alle vier Sekunden nach, höchstens eine Viertelstunde lang, und
  meldet es, sobald das Plugin antwortet.
- **Danach:** „Anwendungspasswort anlegen“ öffnet `wp-admin/authorize-application.php`. Das
  Passwort trägt man dann von Hand in die Verbindung „WordPress“ ein.

Später lässt sich der zweite Schritt automatisch machen: `authorize-application.php` kann das
Passwort über `success_url` an die WebSuite zurückgeben, dann legt sie die Verbindung selbst an.
Das geht nur, wenn die WebSuite über HTTPS erreichbar ist.

**Vorher klären:** Plugins installieren und Einstellungen schreiben ist so mächtig wie die
Updates aus [0.3](../v0-3/index.md) — nur für Admins, nur mit Rückfrage, am besten mit Backup
der Seite.

**Fertig, wenn** eine neue Seite mit Anwendungspasswort und Vorlage angemeldet wird und danach
ihre Plugins installiert, aktiviert und eingerichtet sind — ohne einen Klick in WordPress.

## Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Status |
|---|---|
| **`webseiten.vorlagen`**: die Vorlagen dieser Version gleich als Erweiterung bauen. Der Download des Plugins bleibt im Modul (Grundlage der Anbindung) | ○ |
| **`webseiten.umami`**: Besucher und Kennzahlen aus Umami (Verbindungsart, Zeitplan, Recht `webseiten.analytics`, `WebsiteDay`, Felder an `Website`). `public/` bleibt im Modul und liefert leer, wenn die Erweiterung aus ist - Kampagnen nutzen es | ○ |
