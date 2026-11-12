# Editionen: Community und Business

WebSuite gibt es in zwei Editionen. Der Code ist derselbe, frei unter der AGPL – der Unterschied liegt
darin, **wann** Sie Updates bekommen und ob der **Hersteller** Ihnen hilft. Funktionen werden nie
gesperrt, und es geht nie etwas verloren.

| | Community | Business Updates | Business Support |
|---|---|---|---|
| Preis | kostenlos | mit Lizenzschlüssel | mit Lizenzschlüssel |
| Neue Versionen und Sicherheitsfixes | **14 Tage nach Business** | sofort | sofort |
| Testserver (bekommt die Beta vorab) | – | ja | ja |
| Support des Herstellers | – | – | ja, mit Antwortzeit |
| Docker-Images | öffentlich | über den Lizenzserver | über den Lizenzserver |

Welche Edition läuft, steht oben neben dem Logo, in der Fußzeile, auf der Anmeldeseite und unter
**Einstellungen → Über → Edition**.

## Schlüssel eintragen

Ein Business-Schlüssel beginnt mit `wsb1.` und gilt für **einen Produktionsserver und einen Testserver**.

- **Bei der Installation:** `install.sh --license-key-file <datei>` (oder `--license-key`), mit Docker
  `WEBSUITE_LICENSE_KEY` in der `.env`.
- **Später:** Einstellungen → Über → Edition → **Schlüssel eintragen**. Das darf nur ein Administrator,
  und die WebSuite fragt dafür noch einmal nach dem Passwort.

Die WebSuite zeigt vom Schlüssel nur die letzten vier Zeichen. Er steht nie in einem Protokoll, nie in
einer Sicherung im Klartext und nie in einer Fehlermeldung.

## Was der Lizenzserver erfährt

Die WebSuite prüft den Schlüssel beim Eintragen, jede Nacht und mit **Jetzt prüfen** beim Lizenzserver
des Herstellers. Gesendet werden nur der Schlüssel, eine zufällige Kennung des Servers, seine Rolle
(Produktion oder Test), die Version und der Kanal – **keine Benutzer, keine Adressen, keine Inhalte**.

- **Gesperrt, unbekannt oder ein Server zu viel:** die Installation läuft sofort als Community weiter;
  die Karte „Edition“ nennt den Grund.
- **Lizenzserver nicht erreichbar:** der letzte gute Stand gilt **30 Tage** weiter. Danach läuft die
  Installation als Community, bis er wieder antwortet.

## Umzug auf einen neuen Server

Auf dem alten Server: Einstellungen → Über → Edition → **Server abmelden**. Damit ist seine Rolle beim
Lizenzserver frei, und der alte Server läuft als Community weiter. Dann den Schlüssel auf dem neuen Server
eintragen.

## Updates

Unter **Einstellungen → Über → Updates** wählen Sie den Kanal:

- **Community** – jede Version 14 Tage nach Business.
- **Business** – neue Versionen sofort; der Server lädt sie mit dem Schlüssel über den Lizenzserver.
- **Beta** – die nächste Version, bevor sie für Business fertig ist: für den Testserver (Einstellungen → Über
  → Edition → Rolle **Test**), auf Wunsch nach einer Rückfrage auch für den Produktivserver.

Auf dem Produktivserver mit Business-Schlüssel gibt es dazu:

- **Testserver: … – Übernehmen:** läuft auf dem Testserver eine neuere Version, spielt der Produktivserver
  genau diese ein.
- **Sicherheitsupdates** und **Funktionsupdates**, je **Direkt** (nachts, sobald es sie gibt) oder **Über den
  Testserver** (nachts erst, wenn der Testserver die Version hatte). Die Einstellung gilt für den ganzen Server.

Läuft eine Community-Installation, steht dort, welche Version Business schon hat und in wie vielen Tagen
sie zu Ihnen kommt; Administratoren sehen das höchstens einmal je Woche auch als Hinweis unten rechts.

## Docker

Community-Images sind öffentlich: `forgejo.bit-tag.com/websuite-io/websuite:latest`. Business-Images
lädt man mit dem Lizenzschlüssel über den Lizenzserver:

```bash
echo "$WEBSUITE_LICENSE_KEY" | docker login <registry-des-herstellers> -u lizenz --password-stdin
docker pull <registry-des-herstellers>/websuite:<version>
```

Die Adresse der Registry nennt Ihnen der Hersteller mit dem Schlüssel.

## Support

Mit **Business Support** steht der Kontakt des Herstellers mit Antwortzeit in der Support-Karte oben
rechts (für Administratoren). Fehler melden können alle Editionen über **Support → Fehler melden**.

Technischer Hintergrund: [Editionen (Plan)](../roadmap/v1-3/editionen.md),
[Update-Kanäle](../roadmap/v1-3/kanaele.md).
