# So geht’s: KI

Die Anleitung für alle, die mit der **KI** der WebSuite chatten oder sich Texte vorschlagen lassen. Das
„?“ oben rechts führt von jeder Seite der KI an die passende Stelle hier.

Für Chat und Vorschläge braucht Ihr Konto das Recht **KI benutzen**. Fehlt es, sagt die Seite das; ein
Administrator vergibt es unter **Einstellungen → Organisation → Gruppen und Rechte**.

## Den Chat öffnen

Unten rechts auf jeder Seite steht der runde Knopf **KI fragen**. Ein Klick öffnet den kleinen Chat
darüber. Oben im kleinen Chat:

- **Neue Unterhaltung** – von vorn beginnen.
- **Groß öffnen** – dieselbe Unterhaltung als eigene Seite, links die Liste Ihrer Unterhaltungen.
- **Als Fenster** – als Fenster neben Ihrer Arbeit, zum Verschieben und Größerziehen.

Die App **KI** im App-Menü öffnet die große Ansicht direkt.

## Fragen und antworten lassen

1. Ins Feld **Nachricht an die KI** schreiben.
2. **Enter** oder der Pfeil sendet. Die Antwort kommt Wort für Wort.
3. **Stopp** bricht eine Antwort ab.

Code in einer Antwort hat ein Symbol **Kopieren** und **Herunterladen**. Bilder lädt der Chat nicht
(**Bild nicht geladen**), Links zu nicht erlaubten Adressen bleiben einfacher Text.

Neben jedem Link steht in Klammern, **wohin er führt**, etwa „(firma.de)“. Der Text eines Links kommt von
der KI und kann täuschen – maßgeblich ist die Adresse daneben. Sieht sie fremd aus (oder steht dort
`xn--…`), den Link nicht öffnen.

Sehr lange Unterhaltungen gehen nicht ganz an die KI: Die ältesten Nachrichten fallen weg, Ihre neue
Frage immer mit. Dauert eine Antwort länger als erlaubt, endet sie mit **Die Antwort hat zu lange gedauert
und ist hier abgeschnitten.** Ist Ihre Grenze für den Tag erreicht, sagt der Chat **Deine Grenze für die KI
ist für heute erreicht** – am nächsten Tag geht es weiter.

## Unterhaltungen verwalten

In der großen Ansicht stehen links unter **Unterhaltungen** alle Ihre bisherigen – nur Sie sehen sie.
Oben an einer Unterhaltung:

- **Modell** – wählen, welches Modell des KI-Dienstes antwortet.
- **Umbenennen** (Stift) – eigenen Titel eintragen, mit dem Haken speichern.
- **Unterhaltung löschen** – die Unterhaltung mit allen Nachrichten ist danach weg.

Die **Suche oben in der Kopfzeile** findet Ihre Unterhaltungen nach dem Titel – nur Ihre eigenen.

## Werkzeuge im Chat

Hat ein Administrator MCP-Verbindungen für Ihr Konto freigegeben, stehen sie über dem Eingabefeld neben
dem Schraubenschlüssel. Ein Klick auf eine Verbindung schaltet sie für diesen Chat ein oder aus; der
Tooltip nennt ihre Werkzeuge.

- Was nur liest, führt die KI sofort aus.
- Was Daten ändert, erscheint als Karte **… ausführen?** mit den Werten. Erst **Ausführen** startet es;
  **Abbrechen** lässt es. Bestätigen Sie nicht rechtzeitig, steht dort **Nicht bestätigt**.
- Jede Karte zeigt den Stand (**Läuft**, **Ausgeführt**, **Fehlgeschlagen** …) und lässt sich aufklappen:
  **Werte** und die **Antwort** des fremden Servers.

## Vorschläge an Textfeldern

Ist im Modul die passende Erweiterung an (**KI-Vorschläge für Tickets** am Antwortfeld eines Tickets,
**KI-Vorschläge im CRM** beim Schreiben einer E-Mail an eine Organisation), steht neben dem Feld das Symbol
**Vorschlag der KI**:

1. Das Symbol wählen. Unter **Was gesendet wird** steht, was an die KI geht – mit der Zahl der Zeichen.
2. Optional eine **Anweisung** eintragen, etwa „freundlich, kurz“.
3. **Senden.** Der Vorschlag erscheint darunter.
4. Unter **Übernehmen als** **Ersetzen** (statt dem, was im Feld steht) oder **Anhängen** wählen, dann
   **Übernehmen**. **Noch einmal** schreibt einen neuen Vorschlag, **Verwerfen** schließt ohne Änderung.

Gesendet wird danach nichts von selbst – den Text schicken Sie wie gewohnt ab.

## Einstellungen

Unter **KI → Einstellungen** (Administratoren):

- **Verbindung:** ein OpenAI-kompatibler Dienst (Ollama, vLLM, LiteLLM, ein KI-Gateway …), angelegt
  unter **Einstellungen → Verbindungen → Dienste**, Art „KI“, mit Adresse, Schlüssel und Vorgabe-Modell.
  Daneben steht, welcher Anbieter für Ihr Konto gerade gilt.
- **Grenzen:** **Verlauf je Antwort** (Zeichen, Vorgabe 60 000), **Laufzeit je Antwort** (Sekunden samt
  Werkzeugen, Vorgabe 300), **Anfragen je Konto und Tag** (Vorgabe 300) und **Token je Konto und Tag**
  (Vorgabe 0). 0 heißt keine Grenze. Mit **Speichern** oben.
- **Verbrauch:** je Konto Anfragen und Token heute und in sieben Tagen, darüber die Aufgaben im
  Hintergrund. In **Anfragen/Tag** und **Token/Tag** einer Zeile gilt eine eigene Grenze für dieses Konto
  (leer: die Vorgabe, 0: keine Grenze); gespeichert beim Verlassen des Felds. Jede Frage, jede Runde mit
  Werkzeugen und jeder Vorschlag ist eine Anfrage. Token zählen nur, wenn der KI-Dienst sie meldet.
- **Erweiterungen:** **KI von Libre Workspace** – wer sich über Libre Workspace anmeldet und dort eine
  KI-Stufe hat, chattet ohne eigene Verbindung. Eine hier gewählte Verbindung geht vor.
  **Agenten über n8n** (ab 1.1) – Workflows in n8n stehen im Modell-Menü neben den Modellen;
  angelegt als Verbindung „n8n-Agent (KI)“ ([Agenten über n8n](n8n.md)).

Ohne Anbieter sagt der Chat **Der Chat ist noch nicht eingerichtet.**
