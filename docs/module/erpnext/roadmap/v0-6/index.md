# Buchhaltung 0.6 — DATEV über ERPNext

**Status:** ○ geplant. Gewünscht am 20.10.2026. Braucht [Buchhaltung 0.2](../v0-2/index.md) (ERPNext
installieren) und Core 1.3.

**Entschieden am 20.10.2026: DATEV statt Lexware Office, und zwar über ERPNext.** Gebucht wird in
ERPNext, der Steuerberater bekommt die Daten in DATEV. Lexware Office als zweiter Anbieter ist
zurückgestellt; die frühere Planung steht in der Geschichte des Repositorys.

## Warum über ERPNext und nicht direkt

| | Über ERPNext | Direkt an DATEV |
|---|---|---|
| Was es braucht | zwei fertige Frappe-Apps von ALYF: [`erpnext_datev`](https://github.com/alyf-de/erpnext_datev) und [`erpnext_germany`](https://github.com/alyf-de/erpnext_germany), beide für ERPNext 16 | Partnerschaft im DATEV-Marktplatz, OAuth 2.0 mit SmartLogin des Mandanten, Verträge für DATEV Unternehmen online und Belege online |
| Einrichten beim Kunden | Beraternummer, Mandantennummer, Gegenkonto; für Belege die E-Mail-Adresse aus DATEV Unternehmen online | dazu die Freigabe des Steuerberaters und die Anmeldung über SmartLogin |
| Wer bucht | ERPNext (Steuern, Nummernkreise, Konten) | die WebSuite müsste selbst Buchungssätze bilden |
| Aufwand für uns | Apps ins Image, Einstellungen in die WebSuite | eigene Schnittstelle, Zulassung durch DATEV |

Der direkte Weg wäre nur sinnvoll, wenn die WebSuite ohne ERPNext buchen soll. Das ist nicht der
Plan: ERPNext rechnet, die WebSuite ist die Oberfläche ([Buchhaltung](../../index.md)).

## Was die Apps können (geprüft am 20.10.2026, Zweig `version-16`)

- **`erpnext_datev`**
    - **DATEV-Export:** die Buchungen (GL Entries) im DATEV-Format, als ZIP zusammen mit den
      Stammdaten; der Steuerberater liest sie in sein DATEV ein. Einstellungen: Beraternummer,
      Mandantennummer, Gegenkonto (Vorgabe 9090, damit die Automatikkonten von DATEV nicht doppelt
      Umsatzsteuer rechnen).
    - **DATEV Unternehmen online:** gebuchte Belege gehen von selbst per E-Mail an DATEV –
      Ausgangsrechnungen als PDF, Eingangsrechnungen mit ihren Anhängen, auch Spesen. Braucht ein
      E-Mail-Konto in ERPNext und die Zieladresse aus DATEV Unternehmen online.
- **`erpnext_germany`:** Summen- und Saldenliste, Zusammenfassende Meldung, Prüfung der USt-IdNr.,
  Registerangaben an Firma, Kunde und Lieferant, nur die jeweils letzte Rechnung löschbar
  (lückenlose Nummern), GDPdU-Export für das Finanzamt.

## Punkte

| Punkt | Status |
|---|---|
| Image `modulstack-frappe`: ERPNext, HRMS, `erpnext_germany`, `erpnext_datev` in `apps.json`; installiert nur, was `INSTALL_APPS` nennt ([Frappe](../../../frappe/index.md)) | ○ |
| Einrichtung in ERPNext: Firma, Kontenrahmen SKR03 oder SKR04, Steuervorlagen, Kleinunternehmer – als `setup.provision` der Grundausstattung ([Buchhaltung 0.2](../v0-2/index.md)) | ○ |
| Unter Buchhaltung → Einstellungen ein Abschnitt **DATEV**: Berater- und Mandantennummer, Gegenkonto; geschrieben in die *DATEV Settings* von ERPNext | ○ |
| Abschnitt **DATEV Unternehmen online**: an/aus, Zieladressen je Belegart (Ausgangs-, Eingangsrechnung, Spesen); E-Mail-Konto aus der Verbindung | ○ |
| Seite **Export** in der Buchhaltung: Zeitraum wählen, ZIP für den Steuerberater herunterladen (der Bericht „DATEV“ von ERPNext, durchgereicht wie heute das PDF) | ○ |
| Zustand in den Einstellungen: zuletzt an DATEV geschickt, Fehler beim Versand | ○ |
| Prüfen mit einem echten Mandanten: Export einlesen lassen, ein Beleg in Unternehmen online | ○ |

**Fertig, wenn** der Steuerberater den Export eines Monats ohne Nacharbeit einliest und gebuchte
Rechnungen von selbst in DATEV Unternehmen online stehen – eingerichtet nur in der WebSuite.

## Offen

- **Welcher Weg zum Steuerberater:** Export als Datei (einfach, jeden Monat ein Klick) oder
  Unternehmen online (laufend, braucht den Vertrag)? Vorschlag: beides anbieten, Unternehmen online
  für Belege, den Export für die Buchungen.
- **Kontenrahmen:** SKR03 oder SKR04 – entscheidet meist der Steuerberater.
- **Automatikkonten:** Mit dem Gegenkonto 9090 sind sie aus; wer ein anderes nimmt, darf in ERPNext nur
  auf Konten ohne Automatik buchen. Das muss die Einrichtung festlegen, nicht der Nutzer.

Quellen: [DATEV-Integration in der Doku von ERPNext](https://docs.frappe.io/erpnext/datev-integration),
[Buchungsdatenservice im DATEV-Entwicklerportal](https://developer.datev.de/datev/platform/en/product/40020).
