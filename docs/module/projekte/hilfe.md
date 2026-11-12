# So geht’s: Projekte

Die Anleitung für alle, die Projekte für Kunden planen und abarbeiten. Das „?“ oben rechts führt von
jeder Seite der Projekte an die passende Stelle hier.

## Ein Projekt anlegen

1. **Neues Projekt** in der Liste – oder auf der Seite einer Organisation im CRM unter „Projekte“.
2. Name und Organisation eintragen; **Vorlage** wählen, wenn es eine passende gibt (etwa „Neue
   Webseite“). Dann bringt das Projekt Meilensteine und Aufgaben mit; ihre Fristen zählen ab dem
   **Beginn** des Projekts.
3. **Verantwortlich** ist jemand aus Ihrem Team – nie ein Kunde.

Die **Nummer** des Projekts (`O20417-P1202-PR8`: Organisation, Produkt, Projekt) steht klein unter dem
Namen, neben der Organisation; ein Klick kopiert sie, die Suche findet sie mit und ohne Striche.

## Die Projektseite

**In der Mitte** stehen die **Meilensteine** – je Zeile ein Punkt mit dem Stand (*Offen*, *In Arbeit*,
*Überfällig*, *Erreicht*; der Name steht im Tooltip), der Name, wie viele Aufgaben erledigt sind (`2/5`) und
die Frist. Ein Klick klappt den Meilenstein auf:

- **Status** (*Offen* oder *Erreicht*) und **Frist** ändern,
- die **Aufgaben abhaken** – offene oben, erledigte darunter; ein Klick auf den Titel öffnet die Aufgabe,
- eine **neue Aufgabe** mit Enter im Feld darunter,
- mit dem Auge den Meilenstein im Kunden-Portal zeigen oder ausblenden, mit dem Papierkorb löschen (die
  Aufgaben bleiben),
- **In Deck öffnen**, wenn die Erweiterung *Nextcloud Deck* an ist und das Projekt ein Board hat.

Aufgaben ohne Meilenstein stehen als eigener Eintrag **Ohne Meilenstein** darunter. Einen neuen
Meilenstein legen Sie mit Enter im Feld ganz unten an, daneben **+ Baustein**, wenn die Bausteine an sind.

**Rechts** (am Handy unter den Meilensteinen) stehen unter **Verbindungen** alle Dinge, die zum Projekt
gehören, direkt anklickbar: der **Kunde**, sein **Nextcloud-Ordner** (mit der Erweiterung *Nextcloud-Ordner*
im CRM), die **Tickets** des Projekts (mit *Tickets an Projekten*; mehr als fünf hinter „Alle … zeigen“),
die **Bausteine** an seinen Meilensteinen, das **Produkt** und das **Deck-Board**. Was eine Erweiterung
beiträgt, fehlt, wenn sie aus ist. Darunter Status, Verantwortlich, Kunden-Portal und Termine des Projekts.

**Nextcloud Deck:** Ist die Erweiterung an, wählt ein Administrator unter Verbindungen → *Nextcloud Deck*
mit dem Stift ein Board aus der Nextcloud (Einstellungen → Verbindungen, Art *Nextcloud*). Dann öffnet der
Link dort, an jedem aufgeklappten Meilenstein und oben in jeder Aufgabe das Board in Deck, in einem neuen
Tab. „– kein Board –“ löst die Verbindung.

**Aufgaben als Karten in Deck:** Unter Projekte → Einstellungen → *Nextcloud Deck* schaltet ein
Administrator **Aufgaben mit Karten abgleichen** ein (dabei fragt die WebSuite noch einmal nach dem
Passwort). Dann bekommt im Board jedes Projekts jeder Meilenstein eine Liste mit seinem Namen und jede
Aufgabe eine Karte mit Titel, Beschreibung und Frist; Aufgaben ohne Meilenstein landen in „Ohne
Meilenstein“. Was Sie an einer Aufgabe ändern, steht gleich danach in Deck. Wer in Deck den Titel ändert
oder die Karte erledigt (oder archiviert), sieht das nach ein paar Minuten in der WebSuite. Haben beide
Seiten geändert, gilt die spätere Änderung. Eine gelöschte Aufgabe archiviert ihre Karte – gelöscht wird
in Deck nie etwas; kommt die Aufgabe aus dem Papierkorb zurück, die Karte auch. **In Deck öffnen** an einer
Aufgabe springt dann direkt auf ihre Karte. Der Punkt neben dem Schalter zeigt den letzten Abgleich (rot:
Nextcloud hat nicht geantwortet – im Tooltip steht warum; es wird von selbst wiederholt), der Knopf
daneben gleicht sofort ab. Aus: das Board ist nur verknüpft, wie vorher.

### Liste, Board und Zeitplan

Oben rechts wechseln Sie von **Meilensteine** zu **Liste** (alle Aufgaben nach Meilenstein, aufgeklappt) und
**Board** – und **Zeitplan**, wenn die Erweiterung *Zeitplan* eingeschaltet ist. Die Wahl merkt sich der
Browser:

- **Liste:** abhaken mit dem Kästchen, eine neue Aufgabe mit Enter im Feld darunter. Der Punkt vorn
  zeigt den Status, ein Klick auf den Titel öffnet die Aufgabe.
- **Board:** eine Spalte je Status – *Offen*, *In Arbeit*, *Wartet*, *Erledigt*. Eine Karte ziehen Sie
  in eine andere Spalte oder an eine andere Stelle. Mit der Tastatur: Karte mit Enter öffnen und dort
  den Status wählen.
- **Zeitplan:** je Aufgabe ein Balken von Beginn bis Frist, Meilensteine als Raute, eine Linie für
  heute. Einen Balken ziehen Sie nach links oder rechts – Beginn und Frist rücken um so viele Tage mit.
  Mit der Tastatur: Balken wählen, Pfeiltasten verschieben um einen Tag, Enter öffnet die Aufgabe.
  Aufgaben ohne Beginn und Frist stehen nicht darin.

In der geöffneten Aufgabe stehen **Zuständig**, **Frist**, **Beginn**, **Meilenstein** und die
**Beschreibung**. Darunter die **Anhänge** und die **Kommentare** – Kommentare nur für das Team, Kunden
sehen sie nie. Das Uhr-Symbol zeigt, wer wann was geändert hat.

**Anhänge:** Mit **Datei anhängen** legen Sie Dateien bis 20 MB an die Aufgabe. Bilder und PDF öffnen
im Browser, alles andere wird heruntergeladen. Entfernen kann eine Datei, wer sie angehängt hat.

Gelöschte Aufgaben und Projekte liegen im **Papierkorb** (Einstellungen → Daten → Papierkorb) und lassen
sich dort zurückholen; ein Projekt kommt mit seinen Meilensteinen und Aufgaben zurück.

## Meine Aufgaben

In der Seitenleiste unter **Meine Aufgaben**: alles, wofür Sie zuständig sind, über alle Projekte –
überfällig, heute, die nächsten 7 Tage, später, ohne Frist. Abhaken geht direkt hier.

Die **Glocke** oben meldet sich, wenn Ihnen jemand eine Aufgabe zuteilt, jemand eine Ihrer Aufgaben
kommentiert und wenn eine Frist erreicht ist – je Frist einmal. Was Sie davon nicht wollen, schalten Sie
über das Glocken-Symbol oben auf **Meine Aufgaben** ab; das gilt nur für Ihr Konto.

## Vorlagen

Eine Vorlage entsteht aus einem Projekt: auf der Seite des Projekts das Symbol **Als Vorlage speichern**.
Sie übernimmt Meilensteine, Aufgaben und ihre Beschreibungen; Fristen merkt sie sich als Abstand zum
Beginn. Unter **Vorlagen** in der Seitenleiste legen Sie mit **Neue Vorlage** auch eine leere an.

Ein Klick auf eine Vorlage öffnet sie: Name, Beschreibung und darunter **Meilensteine und Aufgaben**.
Dort legen Sie Meilensteine und Aufgaben an, ändern Titel und **Tage** (ab dem Beginn des Projekts),
schieben sie mit den Pfeilen nach oben oder unten und entfernen sie. Ein Meilenstein ohne Titel steht für
Aufgaben ohne Meilenstein. Löschen Sie eine Vorlage, bleiben die Projekte, die daraus entstanden sind.

**Vorlage je Produkt:** Wenn Ihre WebSuite Produkte aus den Leistungen kennt, wählen Sie in der Vorlage
ein **Produkt**. Wer dann ein Projekt mit diesem Produkt anlegt, bekommt die Vorlage schon vorgeschlagen
– eine andere wählen geht weiterhin.

## Bausteine

Manches gehört nicht zu einem Projekt, sondern zum Kunden: eine **Marketing-Thesis** brauchen Webseite,
Local Ads und bezahlte Werbung gleichermaßen. Solche Ergebnisse heißen **Bausteine** (Erweiterung
*Bausteine*, unter **Einstellungen** der Projekte schaltbar). Ein Meilenstein kann einen Baustein haben –
ist der beim Kunden fertig, ist der Meilenstein erreicht.

**Beispiel: Webseite und Local Ads**

1. **Art anlegen:** unter **Bausteine** in der Seitenleiste **Neue Bausteinart**, Name „Marketing-Thesis“,
   Bereiche und Fragen eintragen (dafür braucht es das Recht *Projekte: Bausteinarten anlegen und ändern*).
2. **In der Vorlage** „Webseite“ auf **+ Baustein** und „Marketing-Thesis“ wählen – das legt den Meilenstein
   „Marketing-Thesis“ mit diesem Baustein an. Bei einem vorhandenen Meilenstein wählen Sie ihn im Feld
   **Baustein**.
3. **Projekt starten:** am Meilenstein steht **Marketing-Thesis ausfüllen**. Ein Klick öffnet die Thesis
   dieses Kunden über den ganzen Bildschirm; ausfüllen und **Fertig** – der Meilenstein ist erreicht.
4. **Local Ads** für denselben Kunden: im Projekt (oder in seiner Vorlage) **+ Baustein** →
   „Marketing-Thesis“. Am Meilenstein steht gleich **Marketing-Thesis vorhanden**, er ist schon erreicht.

Steht am Meilenstein **– Entwurf**, ist der Baustein angefangen; **– zu prüfen** heißt, seine Gültigkeit ist
abgelaufen – öffnen und **Bestätigen**.

**Eine Bausteinart** öffnet sich über den ganzen Bildschirm: oben der Name und wie lange ein fertiger
Baustein gilt, links **So erstellst du das** (Anleitung in Markdown) und die **Bereiche**, in der Mitte die
**Fragen** des Bereichs – Text, langer Text, Auswahl, Link, **Liste** (mehrere Einträge) oder Datei, je mit
**Pflicht**. Über **⋯** bekommt eine Frage einen Hinweis oder wandert in einen anderen Bereich. Gespeichert
wird von selbst.

**Einen Baustein ausfüllen** geht auch an der Organisation im CRM (Karte **Bausteine**) und auf der Seite
**Bausteine**. Ein Entwurf speichert sich von selbst; **Fertig** geht erst, wenn alle Pflichtfragen
beantwortet sind, danach zählt die Version hoch. **Zurück** führt dorthin, woher Sie kamen. Passwörter
gehören nicht in einen Baustein, sondern ins Modul Zugänge.

**Fragen vom Kunden beantworten lassen:** mit dem Kunden-Portal und dessen Erweiterung *Bausteine im
Portal* steht links unter dem Stand **Im Portal freigeben** – alle Fragen oder nur bestimmte Bereiche und
Fragen. Der Kunde beantwortet sie im Portal unter **Fragen für Sie** und schickt sie an Sie (Glocke); fertig
setzen Sie den Baustein selbst. Was Sie nicht freigeben, sieht er nicht – [So geht’s im
Kunden-Portal](../kunden-portal/hilfe.md#fragen-eines-bausteins-an-den-kunden).

## Einstellungen

Unter **Einstellungen** in der Seitenleiste (nur Administratoren) schalten Sie die Erweiterungen der
Projekte ein und aus: Tickets an Projekten, Zeitplan, Bausteine und weitere. Ausgeschaltet verschwindet
alles der Erweiterung; die Daten bleiben und sind beim Einschalten wieder da.

## Aufgaben importieren

Unter **Import** in der Seitenleiste holen Sie Aufgaben aus einer CSV- oder Excel-Datei in Projekte, die
es schon gibt:

1. Datei wählen. Die Spalten werden zugeordnet, so gut es geht – prüfen Sie die Zuordnung.
2. Pflicht sind **Projekt** (Kennung wie `O20005PR4` oder der Name) und der **Titel** der Aufgabe. Dazu
   gehen Beschreibung, Status (*Offen*, *In Arbeit*, *Wartet*, *Erledigt*), Zuständig (Benutzername
   oder E-Mail), Meilenstein, Beginn, Frist (`30.11.2026` oder `2026-11-30`) und Im Portal (ja/nein).
3. Erst die **Probe**, dann **Importieren**. Der Bericht nennt jede Zeile, die nicht ging, mit Grund.

Zuständig sein kann nur, wer zum Team des Unternehmens des Projekts gehört. Einen Meilenstein, den es im
Projekt noch nicht gibt, legt der Import an. Eine Aufgabe mit gleichem Titel im selben Projekt gilt als
schon vorhanden: überspringen oder ergänzen (dann füllt der Import nur leere Felder).

## Was der Kunde im Portal sieht

Nur Projekte mit **Im Kunden-Portal zeigen**. Dort sieht der Kunde Name, Beschreibung, Status, Termine,
Fortschritt und die Meilensteine. Einen Meilenstein blenden Sie mit dem Augen-Symbol aus. Eine Aufgabe
sieht der Kunde nur, wenn Sie in der Aufgabe **Im Kunden-Portal zeigen** einschalten – und dann nur
Titel, Status und Frist, nie die Beschreibung, nie wer zuständig ist, nie Kommentare.

**Anhänge** einer solchen Aufgabe bleiben intern. Soll der Kunde eine Datei sehen, schalten Sie sie an
der Datei mit dem Augen-Symbol **Im Portal zeigen** ein – nur diese Datei, und nur, solange die Aufgabe
im Portal steht.
