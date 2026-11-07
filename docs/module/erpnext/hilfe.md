# So geht’s: Buchhaltung

Die Anleitung für alle, die in der WebSuite Rechnungen und offene Posten ansehen. Gerechnet, gebucht und
nummeriert wird in ERPNext; die WebSuite zeigt, was dort steht. Das „?“ oben rechts führt von jeder Seite
der Buchhaltung an die passende Stelle hier.

Rechnungen und offene Posten sieht, wer das Recht **Buchhaltung: Rechnungen und offene Posten sehen**
hat – ein Administrator vergibt es unter **Einstellungen → Organisation → Gruppen und Rechte**.

## Offene Posten

**Offene Posten** in der Seitenleiste zeigt alle offenen Rechnungen über alle Kunden, die älteste
Fälligkeit zuerst, oben die Summe **Offen gesamt**. Je Rechnung: Nummer, Organisation, Fällig, Offen und
Stand (etwa Offen, Teilweise bezahlt, Überfällig).

- Ein Klick auf die Organisation führt zu ihr ins CRM.
- **PDF öffnen** (Symbol am Ende der Zeile) zeigt die Rechnung.

Haben Sie mehrere Unternehmen, sehen Sie die Rechnungen des Unternehmens, das oben gewählt ist; unter
„Alle“ steht eine Spalte **Unternehmen** dabei.

## Rechnungen einer Organisation

Auf der Seite einer Organisation im CRM steht die Karte **Rechnungen** mit Datum, Betrag, Stand und
**PDF öffnen**. Die Liste wird beim Öffnen der Seite frisch aus ERPNext geholt.

**Organisation einem Kunden in ERPNext zuordnen** (Administratoren): Ist noch kein Kunde zugeordnet, steht
in der Karte eine Auswahl **Kunde in ERPNext** – wenn es passt, mit einem Vorschlag nach dem Namen.

1. Den Kunden wählen und **Zuordnen** – oder
2. **In ERPNext als Kunde anlegen** (das Plus) legt ihn dort mit dem Namen aus dem CRM an.

Danach stehen die Rechnungen dieses Kunden an der Organisation.

## Rechnungen an einer Leistung

Im Formular einer Leistung (Modul Leistungen) steht der Abschnitt **Rechnungen** mit den gebuchten
Rechnungen der Organisation. Kreuzen Sie an, welche zu dieser Leistung gehören – die sieht der Kunde im
Kunden-Portal bei der Leistung. Ist die Organisation keinem Kunden in ERPNext zugeordnet, sagt der
Abschnitt das.

## Einrichten

Unter **Buchhaltung → Einstellungen** (Administratoren):

- **Verbindung:** eine Verbindung „Frappe“ zur Instanz mit ERPNext. Ohne Wahl gilt die des Moduls Frappe.
  Daneben steht, welche Verbindung gerade gilt, wie viele Kunden zugeordnet sind und wann zuletzt
  abgeglichen wurde. Mit **Speichern** übernehmen.
- **Unternehmen** (ab zwei Unternehmen): je Unternehmen die **Company in ERPNext** wählen – jedes sieht dann
  nur die Rechnungen seiner Company. **Company in ERPNext anlegen** (das Plus) legt eine neue mit **Name**
  und **Kürzel** an (Währung EUR, Land Deutschland); das Kürzel steht vor Konten und Belegnummern.
  Dafür fragt die App nach Ihrer Anmeldung, wenn sie länger zurückliegt.

Die Rechnungen aller zugeordneten Kunden holt die WebSuite jede Stunde von selbst.
