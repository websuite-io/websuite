# Webseiten

**Aktuelle Version:** v0.2.0 (Beta)

**Status:** ✅ in Betrieb · **Art:** App · **Code:** `modules/webseiten/` (eigenes Repository folgt)

Alle **WordPress-Seiten** auf einen Blick: läuft sie, wie schnell, wie lange gilt das Zertifikat,
welche WordPress-Fassung, welche Updates stehen an. Dazu das Plugin **„WebSuite für WordPress“**,
das die Seite mit der WebSuite verbindet — für den Status hier und für die
[Kampagnen](../kampagnen/index.md) (UTM ans Formular, Besucher-Kennung für Umami).

## Was dazugehört

- **Übersicht** aller Seiten: Status als Punkt mit Tooltip (läuft / langsam / Fehler / nicht
  erreichbar), Antwortzeit, Zertifikat gültig bis, WordPress-Fassung, Zahl offener Updates,
  letzte Prüfung. Filter „mit Updates“, „mit Fehlern“.
- **Seite im Detail:** Updates von WordPress, Plugins und Themes mit alter und neuer Fassung;
  PHP-Fassung; Ergebnis von „Website-Zustand“ (Site Health); Verlauf der Erreichbarkeit.
- **Besucher aus Umami:** jede Seite mit ihrer Umami-Website verknüpft — Besucher, Seitenaufrufe,
  Absprungrate, Verweildauer, Quellen, UTM-Kampagnen, Seiten, Länder, Geräte, Ereignisse; in der
  Übersicht als Spalten, auf der Detailseite mit Verlauf.
- **Plugin installieren:** Beim Anlegen erkennt die WebSuite, ob unter der Adresse WordPress
  läuft (`/api/webseiten/probe`, über den öffentlichen REST-Index). Dann bietet sie „Plugin
  installieren“ an: Der Knopf lädt die ZIP herunter und öffnet in WordPress „Plugin hochladen“.
  Dort wählt man die Datei, installiert und aktiviert sie. Die WebSuite fragt alle vier Sekunden
  nach und meldet, sobald das Plugin antwortet. Danach öffnet „Anwendungspasswort anlegen“ die
  Seite in WordPress, die eines für die WebSuite erzeugt. Halbautomatisch, weil WordPress über
  seine API nur Plugins von wordpress.org installiert.
- **Widget fürs Dashboard:** „5 Seiten · 2 mit Updates · 1 nicht erreichbar“, dazu Besucher.
- **Meldung**, wenn eine Seite nicht erreichbar ist oder das Zertifikat bald abläuft.

## Woher der Status kommt

| Was | Wie | Braucht |
|---|---|---|
| Erreichbarkeit, Antwortzeit | Abruf der Startseite von der WebSuite aus | nur die Adresse |
| Zertifikat | TLS-Handschlag, Ablaufdatum | nur die Adresse |
| WordPress, PHP, Updates, Site Health | `GET /wp-json/websuite/v1/status` aus dem Plugin | Plugin „WebSuite für WordPress“, Anwendungspasswort |
| Besucher und Kennzahlen | Umami-API (selbst gehostet, ab 2.18) | Verbindung `umami`, je Seite die Umami-Website |

WordPress gibt verfügbare Updates nicht über seine normale REST-API heraus — deshalb das Plugin.

**Wenn die Anmeldung nicht ankommt:** Manche Server (Apache mit PHP-FPM, oft hinter einem
weiteren Proxy) reichen die Kopfzeile `Authorization` nicht an PHP weiter. WordPress sieht dann
kein Anwendungspasswort und antwortet wie bei einem Besucher (`rest_forbidden`, 401). Die
WebSuite schickt die Anmeldung darum auch als `X-WebSuite-Authorization`, und das Plugin legt sie
dorthin, wo WordPress nachsieht (ab Plugin 0.2.1). Geprüft wird das Passwort weiter von WordPress.

**Warum niemand angemeldet ist:** WordPress antwortet auf eine abgelehnte Anmeldung mit
`rest_forbidden` (401) — bei falschem Passwort genauso wie ganz ohne Anmeldung (geprüft gegen
WordPress 7.1). Den Grund kennt erst das Plugin: `GET /wp-json/websuite/v1/ping` (ab 0.2.2,
ohne Anmeldung) meldet nur Ja und Nein — Fassung, ob eine Anmeldung ankam, ob
Anwendungspasswörter eingeschaltet sind und ob es auf der Seite schon eines gibt. Die WebSuite
fragt es bei diesem Fehler mit derselben Anmeldung ab und schreibt den Grund an die Seite:
abgeschaltet, noch keins angelegt, kommt nicht an, oder Benutzer bzw. Passwort falsch. Ein
Konto ohne Administratorrechte ergibt 403.
Jede Seite ist eine [Verbindung](../../backend/verbindungen.md) des Core (Art `wordpress`:
Adresse, Benutzer, Anwendungspasswort aus WordPress → Profil → Anwendungspasswörter); Umami
ist eine weitere (Art `umami`), die alle Seiten teilen. Die [Kampagnen](../kampagnen/index.md)
lesen die Umami-Zahlen hier mit, statt Umami selbst anzubinden.

## Was es heute gibt (0.2)

| Wo | Was |
|---|---|
| `/webseiten` | Übersicht (Datentabelle): Status-Punkt, Name, Adresse, Antwortzeit, Zertifikat, WordPress-Fassung, offene Updates; Filter Status, Updates, Zertifikat; „Seite hinzufügen“, Plugin herunterladen. Ausgefallene Seiten und ablaufende Zertifikate (unter 14 Tagen) einmal je Sitzung als Toast |
| `/webseiten/seite/<id>` | Erreichbarkeit mit Verlauf (jede Prüfung ein Strich), Zertifikat, WordPress mit PHP, Website-Zustand und offenen Updates; „Jetzt prüfen“, bearbeiten, entfernen |
| Besucher (Detailseite) | Aus Umami, Zeitraum 7/30/90/365 Tage: Besucher, Besuche, Seitenaufrufe, Absprungrate, Verweildauer mit Veränderung zum Zeitraum davor; Besucher je Tag als Diagramm; Gruppen Seiten, Quellen, Kanäle, UTM-Kampagnen, Länder, Geräte, Browser, Ereignisse (und auf Wunsch alle 17); Link nach Umami für Echtzeit |
| Besucher (Übersicht) | Spalten „Besucher heute“, „Besucher 7 Tage“ mit Veränderung zur Vorwoche, sortierbar |
| Dashboard | Widget „Webseiten“: Zahl der Seiten, mit Problemen, mit Updates, Besucher in 7 Tagen |
| Tabellen | `webseiten_sites` (gemeinsam; schreibbar nur Name, Adresse, Verbindungen, Umami-Website, Notizen), `webseiten_checks` (nur lesen, 30 Tage), `webseiten_days` (Besucher und Aufrufe je Tag, 90 Tage) |
| API | `POST /api/webseiten/{id}/check` (jetzt prüfen), `GET /api/webseiten/{id}/analytics?days=` und `…/analytics/{gruppe}` (Umami, live), `GET /api/webseiten/umami/{verbindung}/websites?url=` (Auswahl mit Vorschlag nach Domain), `GET /api/webseiten/plugin.zip` |
| Aufgaben ([Zeitpläne](../../backend/zeitplaene.md)) | `webseiten.reachability` alle 15 Minuten, `webseiten.umami` stündlich (heute, 7 Tage, Vorwoche, die letzten 14 Tage einzeln), `webseiten.wordpress` einmal am Tag |
| Verbindungsarten | `wordpress`: Adresse, Benutzer, Anwendungspasswort; die Prüfung fragt das Plugin. `umami`: Adresse, API-Schlüssel (`umami_…`; ältere Fassungen Benutzer und Passwort); die Prüfung listet die Websites |
| Sicherung | Seiten mit Name, Adresse, Notizen und den Verweisen auf ihre Verbindungen (nur deren `id` — Anwendungspasswort und API-Schlüssel bleiben in den Verbindungen des Core und stehen nie in einer Sicherung); dazu der Verlauf der Erreichbarkeit und die Besucher je Tag (diese nur mit dem Recht „Besucherzahlen sehen“). Eingelesen wird nur, was fehlt; Verlauf und Besucher nur von einem Administrator und nur zu Seiten, die es gibt. Auf einem neuen Server die Verbindungen neu anlegen |
| Suche in der Kopfzeile | Seiten nach Name und Adresse, öffnet die Detailseite — nur mit Freigabe für die Webseiten (Einstellungen → Gruppen), wie die Liste |
| Demo-Daten | Auf einer Demo-Instanz sechs erfundene Seiten unter `.example` in jedem Zustand (läuft, langsam, Fehler, nicht erreichbar, Zertifikat läuft ab, Updates offen) mit Verlauf von 24 Stunden und Besuchern von 30 Tagen. Die Prüfung nach Zeitplan geht dort nicht nach außen und lässt den Stand stehen |
| Für andere Module | `modules/webseiten/public/`: `umami_sites()`, `daily_visitors(start, end)`, `visitors_by_campaign(start, end)`, `visitors_by_source(start, end)`, `visitor_journey(kennung, start, end)` (für den Weg des Leads) |

Status: **läuft**, **langsam** (über 3 Sekunden), **Fehler** (HTTP ab 400, Zertifikat ungültig,
zu viele Weiterleitungen), **nicht erreichbar**. Geprüft wird von der WebSuite aus, über den
HTTP-Client des Core (`core/backend/outbound/`); Weiterleitungen werden bis zu fünfmal verfolgt.

### Das Plugin „WebSuite für WordPress“

Liegt unter `modules/webseiten/wordpress/websuite/`; die App liefert es als ZIP zum Hochladen
(WordPress → Plugins → Installieren → Plugin hochladen). Zwei Teile, je einzeln einschaltbar
unter **Einstellungen → WebSuite** in WordPress:

- **Status** (an): `GET /wp-json/websuite/v1/status` — WordPress- und PHP-Fassung, offene
  Updates von Core, Plugins und Themes, Website-Zustand. Nur für Administratoren, angemeldet mit
  einem Anwendungspasswort. Ohne „schöne“ Permalinks fragt die WebSuite `?rest_route=`.
- **Kampagnen** (aus): merkt sich UTM-Parameter und Klick-Kennungen (`gclid`, `fbclid`,
  `li_fat_id`) aus der Adresse für die Sitzung und hängt sie an eingebettete OpnForm-Formulare;
  dazu eine zufällige Besucher-Kennung (`besucher`), die auch an Umami geht (`umami.identify`,
  dort „distinct ID“). Erst einschalten, wenn das Cookie-Banner dafür zustimmen lässt.

Einrichten: Plugin hochladen und aktivieren → in WordPress unter Profil ein Anwendungspasswort
anlegen → in der WebSuite eine Verbindung „WordPress“ anlegen und an der Seite wählen.

## Offen

- Sollen Updates aus der WebSuite heraus angestossen werden können (Version 0.3), oder nur
  angezeigt?
- Wer bekommt die Meldung, wenn eine Seite ausfällt — alle Admins oder eine feste Adresse?

Was geplant ist: [Roadmap](roadmap/index.md).
