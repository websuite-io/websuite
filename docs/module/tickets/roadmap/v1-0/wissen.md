# Fragen im Team und Wissen daraus

**Status:** ○ geplant (6.11.2026). Gewünscht am 6.11.2026. Erweiterung `tickets.wissen`, Teil von
[Ticket 1.0](index.md) (die Zeile „Antworten als Artikel“ dort wird hiermit ausgebaut). Braucht
[Core 1.3.2](../../../../roadmap/v1-3-2/index.md) (Blockeditor) für Artikel und das Modul
[Learn](../../../learn/index.md) für Lektionen.

Mitarbeiter wissen oft nicht, wo etwas steht oder wer es weiß. Sie sollen das als **Frage** an
das Team stellen können – ohne Kunde, ohne Formular. Die Antworten gehen nicht verloren: Sie werden
gespeichert und nach **Thema** geordnet. Wird zu einem Thema oft gefragt, sieht das Team es und
macht daraus mit einem Knopf einen **Artikel**, eine **Lektion** oder ein **Video**. So wird
jede Frage, die zweimal kommt, einmal beantwortet.

## Der Weg einer Frage

| Schritt | Wer | Was |
|---|---|---|
| 1 Fragen | Mitarbeiter | „Frage stellen“ im Konto-Menü (und mit `?`-Kurzbefehl), Dialog mit einem Feld |
| 2 Beantworten | Team | Antwort im Ticket, dabei ein **Thema** wählen |
| 3 Auswerten | Team-Leitung | Übersicht „Fragen nach Thema“ mit Zähler und Trend |
| 4 Verwandeln | Team | aus dem Thema Artikel, Lektion oder Video erstellen |
| 5 Finden | alle | die nächste Frage zum Thema findet schon beim Tippen den Artikel |

Der fünfte Schritt ist der Gewinn: Wer eine Frage tippt, sieht gleich passende Antworten und
Artikel und stellt die Frage oft gar nicht erst.

## 1 Frage stellen

- **Wo:** Eintrag „Frage ans Team“ im Konto-Menü der Kopfzeile (Beitragsplatz des Core, den die
  Erweiterung füllt – der Core nennt das Modul nicht). Am Handy derselbe Eintrag.
- **Dialog:** ein Feld „Was möchtest du wissen?“, ein primärer Knopf „Frage senden“. Mehr
  nicht. Die Seite, von der aus gefragt wird, hängt von selbst an (Adresse und Titel), damit das
  Team weiß, wo jemand nicht weiterkam. Ein kleiner Haken „Seite mitschicken“ lässt sich
  abschalten.
- **Beim Tippen:** unter dem Feld erscheinen bis zu drei **ähnliche beantwortete Fragen** und
  Artikel als Liste (`ui/attachment`, Titel und erste Zeile). Ein Klick öffnet sie. Der Knopf
  „Frage senden“ bleibt immer erreichbar – niemand wird zum Lesen gezwungen.
- **Danach:** Toast „Frage ist beim Team“. Die Frage steht als Ticket in der Liste des Fragenden
  („Meine Fragen“, Statuspunkt wartet/beantwortet); die Antwort kommt als Meldung in die Glocke.
- **Als Ticket:** Typ `frage`, ohne Organisation, in einer eigenen Warteschlange „Fragen“. Kein
  neues Datenmodell für das Ticket selbst, nur die Kennzeichnung (`category = "frage"`, Organisation
  leer).

## 2 Beantworten und einem Thema zuordnen

- Das Team antwortet im Ticket wie sonst auch (Textbausteine, Verlauf).
- Beim **Erledigen** fragt das Ticket nach dem Thema: ein Auswahlfeld mit den vorhandenen Themen,
  darüber **ein Vorschlag der KI** als Chip („Vorschlag: Urlaubsantrag“) – ein Klick übernimmt ihn,
  oder ein neues Thema wird eingetippt. Ohne KI bleibt das Feld frei; ein Ticket lässt sich auch ohne
  Thema erledigen, es zählt dann unter „ohne Thema“.
- **„Als Antwort speichern“:** ein Haken (Vorgabe an) legt Frage und Antwort als **Wissenseintrag**
  ab. Der Bearbeiter sieht den Text vorher und kann ihn kürzen. Gespeichert wird **ohne** Namen des
  Fragenden. Ist etwas Vertrauliches dabei, nimmt der Bearbeiter den Haken weg.
- Die KI schlägt nur vor, entscheidet nie. Sie läuft über den Baustein `ki` mit den dortigen
  Tageslimits; fällt sie aus, fehlt nur der Chip.

## 3 Auswerten: „Fragen nach Thema“

Eine Seite unter **Tickets → Fragen** (`AppSidebarLayout`, ein Eintrag in der Seitenleiste):

| Spalte | Inhalt |
|---|---|
| Thema | Name, anklickbar (zeigt die Fragen und Antworten dazu) |
| Fragen | Zahl im gewählten Zeitraum (30 Tage, 90 Tage, Jahr) und kleiner Verlauf |
| Wer fragt | wie viele verschiedene Mitarbeiter (zeigt „alle fragen“ gegenüber „einer fragt oft“) |
| Stand | Statuspunkt mit Tooltip: **kein Inhalt** (rot), **Entwurf** (gelb), **Artikel/Lektion/Video da** (grün) |
| Aktion | **Artikel schreiben**, **Video aufnehmen**, **Lektion anlegen** (ein primärer Knopf je Zeile, die anderen im Menü) |

- **Sortiert** nach Fragen, Themen ohne Inhalt oben. Filter: „nur ohne Inhalt“.
- **Schwelle:** Ab drei Fragen zu einem Thema in 30 Tagen ohne Inhalt bekommt das Thema ein
  Etikett „Lohnt sich“. Die Schwelle ist je Unternehmen einstellbar.
- **Karte im Dashboard** „Häufige Fragen“ (Widget): die fünf Themen mit den meisten Fragen ohne
  Inhalt, Klick führt in die Seite.
- **Themen zusammenlegen** („Urlaub“ und „Urlaubsantrag“) und umbenennen; die Fragen ziehen mit.
- **Leer-Zustand** (`border-dashed bg-card`): „Noch keine Fragen. Sie erscheinen, sobald jemand
  eine stellt.“

## 4 Aus einem Thema Inhalt machen

Der Knopf nimmt die Fragen und Antworten des Themas als Rohstoff:

- **Artikel:** öffnet den Blockeditor des Core mit einem **Entwurf**: Überschrift = Thema,
  darunter je Frage ein Abschnitt (Frage als Überschrift, Antwort als Text). Auf Wunsch fasst die
  KI die Antworten zu einem Text zusammen; der Autor prüft und ändert.
- **Lektion:** wie Artikel, aber als Lektion in einem Kurs von [Learn](../../../learn/index.md)
  (Auswahl von Bereich/Kurs/Kapitel im Dialog). Über einen öffentlichen Baustein von Learn
  (`public/`), mit `depends_on` in der `module.json`; ohne Learn fehlt nur dieser Weg.
- **Video:** öffnet die Aufnahme (Bildschirm oder Kamera) aus
  [`scripts.video`](../../../skript/roadmap/v0-13/index.md); die Fragen stehen als Stichpunkte
  daneben wie ein Teleprompter-Skript. Gespeichert wird über die Medienablage des Core.
- **Verknüpfung:** Thema → Inhalt (Artikel, Lektion oder Video, auch mehrere). Danach steht der
  Stand grün, und die Fragenden der letzten 30 Tage erhalten eine Meldung („Zu deiner Frage gibt es
  jetzt einen Artikel“), ohne dass jemand daran denken muss.
- **Beim nächsten Beantworten** bietet das Ticket den Artikel an („Artikel einfügen“ neben den
  Textbausteinen), statt neu zu tippen.

## Wer darf was

| Wer | Darf |
|---|---|
| Jeder Mitarbeiter | Fragen stellen, eigene Fragen und deren Antworten sehen, Artikel lesen und suchen |
| Team (Gruppe „Fragen“) | Fragen beantworten, Thema wählen, Wissenseinträge bearbeiten |
| Team-Leitung / Admin | Themen verwalten, Auswertung sehen, Schwelle ändern, Inhalt aus Themen erzeugen |

Die Rechte stehen am Server, nicht nur in der Oberfläche. Fragen anderer sieht nur das Team.
Lesbar für alle sind nur **gespeicherte Antworten ohne Namen**.

## Daten (Vorschlag)

| Tabelle | Felder (Auswahl) |
|---|---|
| `tickets_topics` | Name, Beschreibung, Unternehmen, zusammengelegt in |
| `tickets_topic_links` | Ticket, Thema, Quelle (Hand/KI), gesetzt von |
| `tickets_knowledge` | Ticket (nur Verweis), Frage, Antwort, Thema, Stand (Entwurf/frei), ohne Namen |
| `tickets_topic_content` | Thema, Art (Artikel/Lektion/Video), Verweis auf den Inhalt |

Die Kategorien des Routings (Warteschlange, Zuständiger) bleiben, wie sie sind – **Themen sind etwas
anderes**: mehrere je Ticket möglich, frei wachsend, für die Auswertung, nicht fürs Verteilen.

## Sicherheit und Datenschutz

- Frage und Antwort können Geheimnisse enthalten (Passwörter, Kundendaten). Darum gilt: nichts
  wird gespeichert, was der Bearbeiter nicht gesehen und freigegeben hat; der Haken „Als Antwort
  speichern“ steht nie versteckt.
- Es wird **kein Name** im Wissenseintrag gespeichert. Auswertung „wer fragt“ zählt nur Köpfe und
  ist nur für die Team-Leitung sichtbar, nie als Liste von Namen mit Themen.
- Die KI sieht nur den Text der Frage, nicht den Fragenden. Sie ist abschaltbar.
- Texte aus Fragen werden wie alle Nutzertexte bereinigt (kein `{@html}`, Links über `safeHref`).
- **Aus heißt aus:** alles der Erweiterung trägt die Kennung `tickets.wissen` (Router, Beiträge,
  Widget, Zeitplan, MCP); ein Test schaltet sie ab und zeigt, dass keine Frage-Schaltfläche, kein
  Widget und keine Route mehr da sind.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Beitragsplatz im Konto-Menü der Kopfzeile (Core) und Eintrag „Frage ans Team“ | ½ Tag | ○ |
| Dialog „Frage stellen“ mit Seite mitschicken und Vorschlägen beim Tippen (Suche über Wissenseinträge) | 1½ Tage | ○ |
| Ticket-Typ „Frage“: ohne Organisation, Warteschlange „Fragen“, „Meine Fragen“ | 1 Tag | ○ |
| Themen und Zuordnung beim Erledigen, KI-Vorschlag als Chip | 1½ Tage | ○ |
| Wissenseinträge (Antwort speichern ohne Namen, Haken, Vorschau) | 1 Tag | ○ |
| Seite „Fragen nach Thema“ mit Zähler, Trend, Stand und Schwelle; Themen zusammenlegen | 2 Tage | ○ |
| Dashboard-Karte „Häufige Fragen“ | ½ Tag | ○ |
| Artikel aus Thema (Entwurf im Blockeditor, optional KI-Zusammenfassung) | 1½ Tage + Core 1.3.2 | ○ |
| Lektion aus Thema über öffentlichen Baustein von Learn | 1 Tag + Learn 0.1 | ○ |
| Video aus Thema über `scripts.video` | 1 Tag | ○ |
| „Artikel einfügen“ im Ticket und Meldung an die Fragenden | 1 Tag | ○ |
| Tests: Rechte, kein Name im Eintrag, Zählung, Zusammenlegen, abschalten; Browser-Test mit axe, hell/dunkel, 390 und 1280 px | 2 Tage | ○ |

**Fertig, wenn** ein Mitarbeiter ohne Kunde eine Frage stellt, das Team sie beantwortet und einem
Thema zuordnet, die Auswertung die häufigen Themen zeigt und daraus ein Artikel entsteht, den die
nächste Frage beim Tippen findet.

## Offen

- **Wo liegen die Artikel** – entschieden am 8.11.2026: in [Learn](../../../learn/wissen.md) (Artikel, Learn 0.2). Bevor Learn und der Blockeditor stehen? Zwischenlösung: nur Wissenseinträge
  (Frage und Antwort) ohne Artikel; Artikel und Lektion folgen mit Core 1.3.2 und Learn 0.1.
- **Soll das Kunden-Portal** dieselben Antworten sehen (FAQ für Kunden)? Die ursprüngliche
  Zeile `tickets.wissen` meinte das. Vorschlag: ein Haken je Wissenseintrag „auch im Portal“, aus.
- **Gleiche Themen über Unternehmen hinweg?** Vorschlag: Themen je Unternehmen, wie Kategorien.
