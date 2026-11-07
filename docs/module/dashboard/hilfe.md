# So geht’s: Die Startseite einrichten

Die Anleitung für alle, die ihre Startseite (das Dashboard) einrichten. Was du hier anordnest,
gilt nur für dein Konto; andere sehen ihre eigene Startseite.

## Etwas hinzufügen

Oben rechts **Hinzufügen**:

- **Link hinzufügen** — eine Adresse als Kachel, intern oder nach außen.
- **App installieren** — öffnet den Store in einem Fenster (nur, wenn es den Store gibt).
- **Widget hinzufügen** — der Katalog. Tippe, um zu suchen („Wetter“, „Deck“, „Leads“).

**⌘K** (am Mac) oder **Strg+K** öffnet die Suche: Apps öffnen, Seiten wechseln, Widgets hinzufügen.

## Anordnen

**Bearbeiten** schaltet den Bearbeitungsmodus ein, **Fertig** wieder aus. Gespeichert wird von
selbst.

- **Verschieben:** am Griff (sechs Punkte) ziehen.
- **Größe:** an der Ecke unten rechts ziehen oder im Menü (⋯) *Klein*, *Mittel*, *Groß* wählen.
- **Einstellungen** und **Entfernen** stehen im Menü (⋯) des Widgets.
- **Mit der Tastatur:** den Griff mit Tab erreichen, **Pfeiltasten** verschieben,
  **Umschalt+Pfeiltasten** ändern Breite und Höhe. Ein Bildschirmleser sagt an, wohin.

## Am Handy

Kleine Widgets stehen zu zweit nebeneinander, alles andere über die ganze Breite.

- **Bearbeiten** antippen; **+** oben führt zu Link, App und Widget.
- **Verschieben:** den Griff (sechs Punkte) mit dem Finger halten und ziehen. Am oberen oder unteren
  Rand rollt die Seite mit — so erreichst du jede Stelle, ohne loszulassen.
- **Breite:** die Ecke unten rechts nach rechts ziehen macht ein kleines Widget ganz breit, nach links
  wieder halb. Am Rechner wird es dabei so breit wie ein mittleres Widget.
- **Höhe:** die Ecke nach unten oder oben ziehen; oder im Menü (⋯) eine Größe wählen.

## Seiten

Im Bearbeitungsmodus unter **Seiten** (am Handy das Symbol mit den vier Kacheln):

- **Neue Seite aus Vorlage** — *Übersicht*, *Betrieb*, *Kennzahlen* oder *Leer*.
- **Umbenennen** und **Seite löschen**.
- Mehrere Seiten stehen oben als Umschalter.

## Vorlagen teilen

Eine Seite, die sich bewährt hat, können andere übernehmen:

1. **Seiten → Vorlagen…** öffnen.
2. Oben einen Namen eintragen und **Diese Seite als Vorlage speichern**.
3. Bei der Vorlage **Teilen** wählen und die Gruppen ankreuzen (lesen oder bearbeiten).

Wer die Vorlage sieht, legt sie mit **+** als neue Seite an. Die neue Seite gehört dann ihm;
spätere Änderungen an der Vorlage ändern sie nicht.

## Startseite für eine Gruppe vorgeben

Für Administratoren und alle, denen das Recht *Dashboard: Startseite für Gruppen vorgeben*
gegeben ist (Einstellungen → Gruppen):

1. Eine Vorlage speichern und mit der Gruppe teilen (oben).
2. In **Vorlagen…** bei ihr das Haus-Symbol klicken: *Als Startseite der Gruppen vorgeben*.

Neue Konten der Gruppe sehen sie sofort als Startseite. Jeder kann danach ändern, was er will; über
**Seiten → Auf Vorgabe zurücksetzen** kommt die Vorgabe zurück (das ersetzt alle eigenen Seiten).

## Als Datei mitnehmen

Unter **Seiten → YAML**: eine Seite oder alle exportieren, eine Datei importieren (mit Vorschau,
ersetzen oder anhängen) oder alles als Text bearbeiten. Schlüssel und Passwörter kommen nie in die
Datei. Eine `glance.yml` aus Glance lässt sich ebenso übernehmen.

## Wenn ein Widget nichts zeigt

Jedes Widget sagt, was fehlt:

- **Erst einrichten** (Stecker-Symbol) — etwa ein Board oder einen Ort wählen: im Menü (⋯) unter
  *Einstellungen*.
- **Nicht erreichbar** (Warndreieck) — die Quelle antwortet nicht; Einzelheiten stehen im Tooltip.
  Bei Nextcloud-Widgets führt Administratoren ein Knopf zu den Verbindungen.
- **Nicht verfügbar** — das Modul oder die Erweiterung des Widgets ist abgeschaltet.
- **Kennzahl und Verlauf** zählen, was in den Modulen geschieht (etwa *Organisation angelegt*): in
  den *Einstellungen* des Widgets wählen, was gezählt wird. „Diese Zahl gibt es hier nicht“ heißt: das
  Modul ist aus oder für dich nicht freigegeben. **Aktivität** zeigt nur, was du selbst getan hast.
- Boards und Kalender aus Nextcloud sieht ohne Adminrecht nur, was ein Administrator freigegeben
  hat.
