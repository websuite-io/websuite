# So geht’s: CRM

Die Anleitung für alle, die im **CRM** Organisationen, Kontakte und den Vertrieb pflegen. Das „?“
oben rechts führt von jeder Seite des CRM an die passende Stelle hier.

## Von Excel ins CRM

1. **CRM → Neu → Aus Datei importieren …** und die Datei wählen: Excel (xlsx), CSV oder vCard
   (vcf), höchstens 5 MB und 10 000 Zeilen. Die erste Zeile nennt die Spalten.
2. **Spalten zuordnen:** Erkannte Spalten (Firma, Vorname, E-Mail, Telefon, PLZ, Ort, Status …)
   sind schon gewählt. Eine Spalte ohne Feld wird nicht übernommen. Auch Zusatzfelder lassen sich
   zuordnen.
3. **Dubletten:** Was es schon gibt, erkennt das CRM an gleicher E-Mail, gleichem Namen ohne
   Rechtsform („Müller GmbH“ = „Mueller GmbH & Co. KG“), gleicher Domain oder Telefonnummer.
   Wählen Sie **Überspringen**, **Ergänzen** (nur leere Felder füllen, neuer Ansprechpartner
   kommt dazu) oder **Trotzdem neu anlegen**.
4. **Probe-Lauf:** prüft jede Zeile genau wie der Import, legt aber nichts an. Der Bericht zeigt,
   was neu wäre, was eine Dublette ist und welche Zeile warum nicht geht (etwa eine
   Telefonnummer ohne Vorwahl).
5. **Importieren.** Fehlerhafte Zeilen halten die anderen nicht auf; bessern Sie sie in der Datei
   nach und importieren Sie noch einmal – was schon da ist, wird jetzt als Dublette erkannt.

Hat eine Zeile keinen Firmennamen, wird die Person selbst die Organisation. Ohne Vor- und Nachname
gehören E-Mail und Telefon der Organisation.

**Zurück nach Excel:** In der Liste **Exportieren → Als Excel** oder **Als CSV** – genau die Zeilen,
die Suche und Filter gerade zeigen. Das geht mit dem Recht „Daten exportieren“.

## Dubletten

**CRM → Dubletten** listet Paare, die dieselbe Firma sein könnten, mit Punkten (bis 100) und Grund.
Steht eine mögliche Dublette an einer Organisation, sehen Sie den Hinweis auch dort. Schon beim
Anlegen fragt das CRM nach, wenn es eine ähnliche gibt.

- **Zusammenführen** öffnet die Vorschau: Oben wählen Sie, welche Organisation bleibt, darunter je
  Feld den Wert. Notizen lassen sich aneinanderhängen.
- **Was mitzieht:** Kontakte, Chronik, Wiedervorlagen und alles aus anderen Apps – Tickets,
  Projekte, Leistungen, Gespräche, die Herkunft aus Kampagnen. Die Vorschau nennt die Zahlen.
- **Was verloren gehen kann:** Was es je Organisation nur einmal gibt – der Ordner in Nextcloud, die
  Verknüpfung mit einem Kunden in ERPNext, der eigene Ansprechpartner im Portal –, behält die
  bleibende. Hat die andere auch einen, entfällt deren. Die Vorschau nennt es, und Sie bestätigen es
  eigens.
- **Kunden im Portal:** Haben Beteiligte Zugänge im Kunden-Portal, sehen diese Kunden danach alles der
  zusammengeführten Organisation – Tickets, Projekte, Rechnungen, Dokumente. Auch das bestätigen Sie
  eigens.
- **Wenn es nicht geht:** Zieht etwas mit, das Sie nicht sehen oder nicht ändern dürfen (eine App,
  die für Ihre Gruppen nicht freigegeben ist, Daten eines Unternehmens, zu dem Sie nicht gehören),
  nennt die Vorschau es, und Zusammenführen ist gesperrt – das kann dann jemand mit diesen Rechten.
- **Danach:** Alte Links und Lesezeichen führen zur bleibenden Organisation; in ihrer Chronik steht
  „Zusammengeführt“. Rückgängig machen lässt es sich nicht – darum fragt die App vor dem
  Zusammenführen immer noch einmal nach Ihrer Anmeldung. Über einen API-Schlüssel und in der Demo
  geht es nicht.
- **Keine Dublette** (Symbol mit durchgestrichenem Auge) nimmt ein Paar aus der Liste.

## Wiedervorlagen

„Am Dienstag wieder anrufen“ geht nicht mehr verloren:

1. An der Organisation unter **Wiedervorlagen** auf **+**: was, wann (Morgen, in 3 Tagen, in einer
   Woche …), wer, auf Wunsch an welchen Kontakt.
2. **CRM → Wiedervorlagen** zeigt Ihre: überfällig, heute, später. Die Zahl in der Seitenleiste ist,
   was heute fällig ist. Umschalten auf alle im Team oder auf erledigte.
3. Am Morgen meldet die **Glocke** oben, wie viele heute fällig sind – einmal am Tag.
4. **Erledigt** (Haken) schreibt einen Eintrag in die Chronik der Organisation.

## Viele auf einmal ändern

In der Liste Zeilen anhaken: Status und Zuständige setzen Sie direkt in der Leiste darüber.
**Feld setzen …** (Stift) setzt Quelle, Art, Branche, Ort, Land oder ein Zusatzfeld – etwa ein
Auswahl- oder Ja/Nein-Feld, das als Markierung dient – für alle ausgewählten. **Löschen**
(Papierkorb) fragt vorher nach.

## Wer hat was geändert – und gelöscht

- Das Symbol **Änderungen** (Uhr) an Organisation und Kontakt zeigt jede Änderung: wer die
  Telefonnummer geändert hat, wann und auf welchem Weg (App, API, Import, Automation …), alt und neu.
  Den Status je Unternehmen zeigt weiter die Chronik.
- **Löschen** legt eine Organisation mit ihren Kontakten in den **Papierkorb**; ihre Chronik ist
  so lange aus der Liste. Unter **Einstellungen → Daten → Papierkorb** holen Sie sie
  zurück – mit derselben Nummer. Ein Kontakt kommt erst, wenn seine Organisation zurück ist. Nach der
  Frist (30 Tage, einstellbar) geht beides endgültig; endgültig löschen dürfen nur Administratoren.
- **Zusammenführen** löscht die doppelte Organisation endgültig – ihre Nummer führt zum Ziel.
