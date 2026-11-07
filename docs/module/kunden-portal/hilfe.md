# So geht’s: Kunden-Portal

Die Anleitung für das **Team**, das Kunden ins Portal bringt und betreut. Kunden selbst finden im
Portal eine kurze Hilfe unter „?“ oben rechts (`/kundenportal/hilfe`: Anmelden, Anliegen, Rechnungen,
Konto).

## Einen Kunden einladen

1. Im CRM die Organisation öffnen, Karte **Portal**.
2. **Einladungslink erstellen** – die Adresse ist vorbelegt (Ansprechpartner, sonst die Mail der
   Organisation); auf Wunsch geht der Link per Mail, auf Wunsch geben Sie Rechte vor.
3. Wer den Link als Erster einlöst, wird **Portal-Admin** seiner Organisation und legt weitere Zugänge
   selbst an. Der Link gilt 14 Tage und einmal; widerrufen in der Liste der offenen Einladungen.

## Was ein Zugang sieht

Unter **Zugänge** (im CRM oder im Portal beim Portal-Admin): alle Projekte oder eine Auswahl,
Rechnungen (keine, ihrer Projekte, alle), nur lesen, Zugänge verwalten. Was ein Zugang nicht sehen
darf, gibt es für ihn nicht. **Kundenansicht** (Knopf an der Organisation) zeigt das Portal so, wie der
Kunde es sieht – nur lesen.

Nummern von Anliegen und Projekten sieht der Kunde klein mit Strichen (`O13398-PR8-T3`); in seinen Mails
stehen sie ohne Striche.

Administratoren finden einen Zugang auch über die **Suche oben in der Kopfzeile** (Name, E-Mail oder
Benutzername); ein Klick öffnet seine Organisation im CRM mit der Karte **Portal**.

## Dokumente freigeben

Mit der Erweiterung *Dokumente im Portal* (Kunden-Portal → Erweiterungen):

- **Hochladen:** an der Organisation im CRM, Karte **Dokumente im Portal** → **Datei freigeben**; auf
  Wunsch nur für Portal-Admins (etwa Verträge). Kunden laden sie unter **Dokumente**.
- **Aus Nextcloud:** hat die Organisation einen Nextcloud-Ordner (Karte **Nextcloud**), schalten Sie
  unter CRM → Einstellungen → Kunden-Portal **Nextcloud-Ordner der Organisation zeigen** ein. Dann
  sieht jeder Zugang der Organisation die Dateien im Unterordner **Freigegeben** – was Sie dort
  hineinlegen, ist freigegeben, was Sie herausnehmen, nicht mehr (nach spätestens einer Minute).
  Unterordner darin und der Rest des Kundenordners bleiben intern.
- **Uploads der Kunden** (wenn erlaubt): landen mit Nextcloud-Ordner im Unterordner **Vom Kunden**,
  sonst auf dem Server; überschrieben wird nie, ein gleicher Name bekommt „(2)“. Beide Unterordner
  heißen je Unternehmen, wie Sie es einstellen.

## Fragen eines Bausteins an den Kunden

Mit der Erweiterung *Bausteine im Portal* (CRM → Einstellungen → Kunden-Portal, Erweiterungen; dazu müssen die
[Bausteine](../projekte/hilfe.md#bausteine) der Projekte an sein):

1. Den Baustein öffnen (etwa **Marketing-Thesis ausfüllen** am Meilenstein) und links unter dem Stand
   **Im Portal freigeben** – **Alle Fragen** oder **Nur diese Fragen** (ganze Bereiche oder einzelne Fragen).
2. Darunter steht **Im Portal: wartet auf Kunde**. Der Kunde sieht die Fragen auf seiner Startseite und
   unter **Fragen für Sie**, beantwortet sie und klickt **An das Team senden**.
3. Sie bekommen eine Meldung in der Glocke; am Baustein steht **vom Kunden gesendet am …**. Prüfen,
   ergänzen und selbst **Fertig** setzen – das kann der Kunde nicht.

Was Sie nicht freigeben, sieht der Kunde nicht – auch nicht Ihre Antworten darin und nicht „So erstellst
du das“. Ändert der Kunde einen fertigen Baustein, wird er wieder ein Entwurf. **Erneut freigeben**, wenn
noch etwas fehlt; **Freigabe ändern → Freigabe beenden**, wenn er die Fragen nicht mehr sehen soll (seine
Antworten bleiben). Die Fragen sieht nur, wer das Projekt sieht, in dem der Baustein entstand (ohne
Projekt: wer alle Projekte sieht); ein Zugang „nur lesen“ liest nur.

## Wenn ein Kunde nicht hereinkommt

- **Passwort vergessen:** auf der Anmeldeseite „Passwort vergessen“, oder an der Organisation
  „Einladung erneut senden“ (neuer Anmeldelink per Mail).
- **Handy verloren** (zweiter Faktor): am Zugang **Zweiten Faktor zurücksetzen** – der Zugang wird
  überall abgemeldet und richtet ihn bei der nächsten Anmeldung neu ein, wenn er Pflicht ist.
- **Neue E-Mail-Adresse:** ändert der Kunde selbst unter **Konto** – kurz nach dem Anmelden, mit
  Bestätigung an die neue Adresse; die alte erfährt davon. Der Kontakt im CRM bleibt verknüpft, seine
  Adresse im CRM pflegen Sie.
- **Fremde Anmeldung bemerkt:** unter **Konto → Anmeldungen** sieht der Kunde Zeit, Browser und
  gekürzte Adresse jeder Anmeldung und meldet andere Geräte ab („Überall sonst abmelden“). Sperren
  können Sie den Zugang im CRM.
- **Nach dem Rückspielen einer Sicherung auf einem neuen Server:** Zugänge stehen nicht in der
  Sicherung – laden Sie die Kunden neu ein ([warum](index.md#nach-dem-rückspielen-einer-sicherung)).

## Welche Mails Kunden bekommen

Bei einer Antwort „an den Kunden“ und beim Status „wartet“ oder „erledigt“ – je Zugang abschaltbar
unter **Konto → Benachrichtigungen**. Ist die Zufriedenheit an (Tickets → Erweiterungen), steht der
Link zur Bewertung in der Mail „erledigt“ – eine Mail, nicht zwei.
