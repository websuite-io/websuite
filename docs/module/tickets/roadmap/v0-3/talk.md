# Nextcloud Talk am Ticket

**Status:** ○ geplant. Gewünscht am 20.10.2026. Teil von [Ticket 0.3](index.md), als Erweiterung
`tickets.nextcloud_talk`. Braucht aus dem Core **Verbindungen je Konto**
([Core 1.3](../../../../roadmap/v1-3/index.md#verbindungen-je-konto)).

Zu jedem Ticket gibt es einen Chat. Er öffnet sich **in der WebSuite**, mit einer eigenen
Oberfläche aus den Bausteinen des Core (shadcn-svelte). Die Nachrichten liegen aber **in
Nextcloud Talk**: Wer in Talk schreibt, steht im Chat der WebSuite, und umgekehrt. Talk ist die
Quelle, die WebSuite ist eine zweite Oberfläche dafür.

## Entschieden

**Entschieden am 20.10.2026:**

| Frage | Antwort |
|---|---|
| Wofür gibt es eine Unterhaltung? | **Eine je Ticket.** Sie wird beim ersten Öffnen des Chats angelegt, als Gruppen-Unterhaltung „Ticket #123 – Titel“, mit einem Link zurück zum Ticket in der Beschreibung. |
| Unter wessen Namen erscheinen Nachrichten aus der WebSuite? | **Unter dem eigenen Nextcloud-Konto.** Jede Person verbindet ihr Konto einmal; danach schreibt sie in Talk als sie selbst. |
| Wer nimmt teil? | **Team und Kunde.** Das Team sieht den Chat am Ticket und in Talk, der Kunde im Kunden-Portal. |

## Wie es funktioniert

```
 Team in der WebSuite ─┐                     ┌─ Team in Talk (App, Browser)
                       ├─ Talk-API ─ Talk ───┤
 Kunde im Portal ──────┘   (über das Backend) └─ Benachrichtigungen von Nextcloud
```

- **Die Unterhaltung legt das Konto der Verbindung an** (Art `nextcloud`, wie bei Deck). Es ist
  in jeder Unterhaltung Moderator. Es holt die Nachrichten für die Kopie in der WebSuite und
  schreibt die Nachrichten des Kunden.
- **Teilnehmer** sind die Zugeteilten des Tickets und die Gruppe des Teams in Nextcloud
  (einstellbar). Wird jemand zugeteilt, kommt er dazu.
- **Schreiben** geht mit dem eigenen Konto der Person: `POST /ocs/v2.php/apps/spreed/api/v1/chat/{token}`,
  angemeldet mit ihrem App-Passwort. Hat jemand sein Konto noch nicht verbunden, zeigt der Chat
  „Mit Nextcloud verbinden“ statt des Eingabefelds.
- **Der Kunde** schreibt im Kunden-Portal. In Talk erscheint seine Nachricht über das Konto der
  Verbindung, mit seinem Namen davor („Kunde (Anna Müller): …“). Die Unterhaltung bleibt privat;
  der Browser des Kunden spricht nie mit Nextcloud. Die WebSuite merkt sich, welche Nachrichten
  vom Kunden kamen, und zeigt sie im Chat ohne den Vorsatz.
- **Was der Kunde sieht:** Alles in dieser Unterhaltung. Wie bei den Kommentaren in Deck gilt:
  **Interne Absprachen gehören nicht in diesen Chat**, sondern in die internen Notizen am Ticket.

## Verbinden mit dem eigenen Konto

Mit **Login Flow v2** von Nextcloud. Das geht ohne eine öffentliche HTTPS-Adresse der WebSuite,
weil sie nachfragt, statt angerufen zu werden:

1. Die WebSuite fragt `POST /index.php/login/v2` und bekommt eine Anmeldeseite von Nextcloud
   und einen Prüfschlüssel.
2. Die Person öffnet die Seite in einem neuen Fenster, meldet sich bei Nextcloud an (auch über
   die gemeinsame Anmeldung von Libre Workspace) und bestätigt „WebSuite“.
3. Die WebSuite fragt mit dem Prüfschlüssel nach, bis Nextcloud ein **App-Passwort nur für diese
   Person** liefert, und legt es als Verbindung **ihres Kontos** ab.

Trennen kann man in Nextcloud (Geräte und Sitzungen) oder unter Einstellungen → Verbindungen.

## Synchronisieren

Talk ist die Quelle. Die WebSuite hält eine **Kopie** der Nachrichten je Ticket (Tabelle
`tickets_nextcloud_talk_message`): für das Kunden-Portal, für die Suche, für ungelesene
Nachrichten an der Liste und damit der Chat sofort da ist.

| Wann | Wie |
|---|---|
| **Chat ist offen** | Das Backend wartet bei Talk auf neue Nachrichten (`GET …/chat/{token}?lookIntoFuture=1&timeout=25&lastKnownMessageId=…`, Long-Polling) und reicht sie an den Browser weiter. Neue Nachrichten erscheinen damit nach Sekundenbruchteilen. |
| **Im Hintergrund** | Jede Minute (Zeitplan des Core): Unterhaltungen mit neuer Aktivität (`GET /room`, `lastActivity`) holen, neue Nachrichten in die Kopie. |
| **Bearbeiten und Löschen** | Kommen als Systemnachrichten `message_edited` / `message_deleted`; die Kopie wird angepasst, nicht doppelt gezeigt. |
| **Nachricht aus der WebSuite** | Mit `referenceId` (eine zufällige SHA-256), damit die Antwort von Talk der eigenen Nachricht zugeordnet wird und sie nicht doppelt erscheint. |
| **Talk nicht erreichbar** | Nachrichten warten in einer Warteschlange wie bei Deck (`Outbox`) und gehen raus, sobald Talk wieder antwortet; im Chat mit „wird gesendet“. |

Webhooks braucht es nicht. Damit hängt dieser Plan **nicht** an Core 1.1.

## Die Oberfläche

Aus den Bausteinen des Core (`ui/` mit shadcn-svelte), im Design der WebSuite:

- **Wo:** am Ticket als Abschnitt „Chat“; auf dem Desktop auch als eigenes Fenster
  (Fensterart `tickets.talk`); im Kunden-Portal am Anliegen.
- **Nachrichten** als Blasen, eigene rechts, andere links mit Profilbild aus Nextcloud (über das
  Backend geholt); aufeinanderfolgende Nachrichten derselben Person zusammengefasst; Datum als
  Trenner; Uhrzeit im Tooltip.
- **Inhalt:** Markdown wie in Talk, Erwähnungen (`@name`) und Links aus `messageParameters`,
  geteilte Dateien als Anhang (`ui/attachment`), Antworten auf eine Nachricht mit Zitat.
- **Eingabe:** Enter sendet, Umschalt+Enter macht eine neue Zeile; eigene Nachrichten bearbeiten
  (bis 24 Stunden) und löschen (bis 6 Stunden), wie Talk es erlaubt.
- **Ungelesen:** ein Punkt am Ticket in der Liste und an der Organisation im CRM; der Lesestand
  geht nach Talk (`setReadMarker`).
- **„In Talk öffnen“** als Link für alles, was die WebSuite nicht nachbaut (Anrufe,
  Bildschirm teilen, Umfragen).

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Core: Verbindungen je Konto ([Core 1.3](../../../../roadmap/v1-3/index.md#verbindungen-je-konto)) | 1–2 Tage | ○ |
| Erweiterung `tickets.nextcloud_talk`: Client für Talk (Unterhaltung anlegen, Teilnehmer, Nachrichten lesen, schreiben, bearbeiten, löschen, Lesestand), Tests gegen ein nachgebautes Talk | 2 Tage | ○ |
| „Mit Nextcloud verbinden“: Login Flow v2, App-Passwort als Verbindung des Kontos | 1 Tag | ○ |
| Unterhaltung je Ticket: anlegen beim ersten Öffnen, Teilnehmer aus Zuteilung und Team-Gruppe | 1 Tag | ○ |
| Kopie und Abgleich: Long-Polling für offene Chats, Zeitplan im Hintergrund, Bearbeiten/Löschen, Warteschlange | 2–3 Tage | ○ |
| Oberfläche: Chat am Ticket und als Fenster; Blasen, Markdown, Erwähnungen, Anhänge, Antworten, Eingabe | 3 Tage | ○ |
| Kunden-Portal: Chat am Anliegen, Nachrichten des Kunden über das Konto der Verbindung | 1 Tag | ○ |
| Ungelesen an Liste und Organisation; Lesestand nach Talk | 1 Tag | ○ |
| Gegen ein echtes Talk prüfen | Stunden | ○ |

Zusammen etwa **zwei Wochen**.

## Offen

- **Der Kunde als echter Gast in Talk?** Dafür müsste die Unterhaltung öffentlich sein
  (Gast-Link). Das ist bewusst nicht der erste Schritt: Wer den Link hat, könnte mitlesen. Mit
  Passwort am Link ginge es; dann schriebe der Kunde unter eigenem Namen statt über das Konto der
  Verbindung.
- **Welche Gruppe ist „das Team“** in Nextcloud? Einstellbar; Vorschlag: die Gruppe, die auch
  das Deck-Board teilt.
- **Dateien aus dem Chat** als Anhänge am Ticket übernehmen, oder nur im Chat zeigen?
- **Talk und Deck zusammen:** Kommt ein Ticket aus Deck, gehören Karte und Unterhaltung zusammen;
  der Link zur Karte steht dann auch in der Beschreibung der Unterhaltung.

Geprüft gegen die Doku von Talk (`nextcloud-talk.readthedocs.io`, Kapitel Chat, Unterhaltungen,
Bots) am 20.10.2026: Chat unter `/ocs/v2.php/apps/spreed/api/v1/chat/{token}` mit Long-Polling
(`lookIntoFuture`, `timeout` bis 60 s, `lastKnownMessageId`, Kopfzeile `X-Chat-Last-Given`),
Senden mit `referenceId`, Bearbeiten (24 h) und Löschen (6 h); Unterhaltungen unter
`/ocs/v2.php/apps/spreed/api/v4/room`. Die Teilnehmer-Schnittstelle und Login Flow v2 werden
beim Bauen geprüft.
