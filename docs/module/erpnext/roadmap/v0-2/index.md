# ERPNext 0.2 — installieren, einrichten, öffnen

**Status:** ○ geplant. Gewünscht am 20.10.2026. Braucht [ERPNext 0.1](../v0-1/index.md), [Frappe 0.1](../../../frappe/roadmap/v0-1/index.md), Core 1.3
([Apps: verbinden oder installieren](../../../../roadmap/v1-3/apps.md)) und
[Libre Workspace 0.2](../../../libreworkspace/roadmap/v0-2/index.md#app-aus-einer-vorlage-installieren).

**Ziel:** Auf einem Server mit Libre Workspace drückt ein Admin in der Buchhaltung auf
„ERPNext installieren“. Danach läuft ein ERPNext unter `erp.$DOMAIN`: deutsch eingerichtet, auf
Wunsch mit Demo-Daten, mit Anmeldung über Libre Workspace. Die WebSuite ist schon verbunden.
Gearbeitet wird in den Modulen (Buchhaltung, später Personal). Ein Knopf unten in der
Seitenleiste öffnet ERPNext selbst, wenn man dort etwas braucht, das die WebSuite nicht zeigt.

**ERPNext ist das Backend, die WebSuite die Oberfläche.** Wir bauen kein eigenes ERPNext. Auf
das Standard-ERPNext kommen eigene Frappe-Apps: eine Grundausstattung, Branchenpakete und bei
Bedarf Anpassungen je Kunde. Wie das geschichtet ist: [ERPNext anpassen](anpassen.md).

**ERPNext ist eine Frappe-App unter mehreren.** Installiert wird eine Frappe-Instanz, auf der nur
liegt, was die gewählten Erweiterungen brauchen — hier ERPNext, mit dem Modul HR auch HRMS, für
das CRM vielleicht nur Frappe CRM. Wie das zusammengeht: Modul [Frappe](../../../frappe/index.md).

## Ablauf der Installation

1. **Prüfen:** genug RAM (4 GB und mehr) und Platte; die Prüfung aus den Server-Apps gibt es schon.
2. **Fragen** (ein Dialog unter Buchhaltung → Einstellungen): Firma, Kontenrahmen (SKR03 oder
   SKR04), Kleinunternehmer ja/nein, Branchenpaket, Demo-Daten ja/nein.
3. **Installieren über Libre Workspace:** die Vorlage aus dem Katalog (Compose mit unserem Image,
   MariaDB, Redis, Workern, Planer) wird ein Modul von Libre Workspace, mit Caddy-Block unter
   `erp.$DOMAIN` — derselbe Weg wie eigene Apps heute (`custom_app.py`).
4. **Nacharbeit im Container:** `bench new-site`, `install-app modulstack_base erpnext modulstack_erp`,
   mit Personal auch `hrms`, und die gewählten Pakete, dann `bench execute modulstack_erp.setup.provision` mit den Antworten.
   Ergebnis: eingerichtete Firma, Benutzer `modulstack` mit API-Schlüssel.
5. **Anmeldung:** Libre Workspace legt einen OIDC-Client für ERPNext an; `provision` trägt ihn
   in ERPNext als *Social Login Key* ein. Wer sich anmelden darf, entscheidet das Recht
   „ERPNext öffnen“ in der WebSuite ([unten](#wer-erpnext-öffnen-darf)).
6. **Verbinden:** das Modul Frappe legt die Verbindung `frappe` an (interne Adresse, Adresse für den
   Browser, Schlüssel) und wählt sie in der Buchhaltung.

Ohne Libre Workspace läuft derselbe Ablauf später über den Docker-Installer des Core; die
Vorlage ist dieselbe.

## Vorhandenes ERPNext verbinden

Ein fremdes ERPNext ohne unsere Apps geht weiter: Kunden, Rechnungen, offene Posten und der
Knopf „In ERPNext öffnen“. Das Modul fragt `modulstack_base.api.info`; fehlt die App, gibt es
keine Anmeldung über Libre Workspace und keine Seiten der Branchenpakete, und die Einstellungen
sagen es mit einem Punkt samt Tooltip.

## Absprung in ERPNext

- **Unten in der Seitenleiste** der Buchhaltung ein Symbolknopf „In ERPNext öffnen“ (`ghost` mit
  `Hint`), neuer Tab.
- **An jeder Zeile** (Rechnung, Kunde) derselbe Knopf, direkt auf den Beleg
  (`/app/sales-invoice/<name>`, `/app/customer/<name>`).
- Die Verbindung `frappe` ([Modul Frappe](../../../frappe/index.md#eine-verbindung-für-alle)) hat dafür das Feld **Adresse für den Browser** (`public_url`);
  die WebSuite selbst spricht weiter über die interne Adresse.
- Den Knopf sieht nur, wer das Recht dazu hat ([unten](#wer-erpnext-öffnen-darf)).
- ERPNext erscheint dadurch **nicht** im App-Menü — eine Verbindung ist keine App
  ([Anbieter](../../../../roadmap/v1-3/anbieter.md)); das ist das Ziel `link` aus diesem Plan.

## Wer ERPNext öffnen darf

Entschieden am 20.10.2026: über die [Rechte der Module](../../../../roadmap/v1-3/index.md#rechte-der-module)
des Core. Unter Einstellungen → Gruppen bekommt eine Gruppe oder ein einzelnes Konto das Recht
**„ERPNext öffnen“** (`erpnext.open`). Wer es hat, sieht den Knopf. Die WebSuite legt für ihn in
ERPNext ein Konto an und schaltet es frei; wer das Recht verliert, dessen Konto in ERPNext wird
gesperrt. Wer es nicht hat, arbeitet nur in der WebSuite. Welche Rollen das Konto in ERPNext
bekommt, steht in der Grundausstattung (zuerst eine Rolle „Buchhaltung“, später je Paket).

## Seiten aus Beschreibungen

Damit neue Seiten — für Personal, für Branchenpakete — fast nur Beschreibung sind:

- **Proxy** `/api/erpnext/resource/<doctype>`: lesen, anlegen, ändern, nur für DocTypes aus einer
  Liste im Modul; wer was darf, sagt der Core.
- **Allgemeine Liste und Detailansicht** im Modul: eine Seite nennt DocType, Spalten, Filter und
  Felder. Beschriftungen kommen aus den Meta-Daten von ERPNext (deutsch oder englisch).
- **Seiten eines Pakets** erscheinen nur, wenn `info` das Paket meldet.

## Punkte

| Punkt | Status |
|---|---|
| `depends_on: ["frappe"]`; die Buchhaltung meldet ihre Apps (`erpnext`, `modulstack_erp`, mit Personal `hrms`) beim [Modul Frappe](../../../frappe/roadmap/v0-1/index.md) an; Installation, Image und Verbindung kommen von dort | ○ |
| Frappe-App `modulstack_erp`: Felder und Rollen als Fixtures, deutsche Voreinstellungen, `setup.provision` (mit Demo-Daten), Rollen für die Konten aus der WebSuite | ○ |
| Knopf „In ERPNext öffnen“ in der Seitenleiste und an jeder Zeile — Tab oder Fenster wählbar ([ERPNext als Rückgrat](../../../frappe/roadmap/v0-1/erpnext-rueckgrat.md)) | ○ |
| Recht `erpnext.open` ([Core: Rechte der Module](../../../../roadmap/v1-3/index.md#rechte-der-module)); Konten in ERPNext anlegen, freischalten, sperren, wenn sich das Recht ändert | ○ |
| Erkennen, ob `modulstack_base` und `modulstack_erp` da sind; ohne sie Grundfunktion und Hinweis in den Einstellungen | ○ |
| Proxy für DocTypes mit Liste und Rechten; allgemeine Liste und Detailansicht aus Beschreibung — gebaut im [Modul Frappe](../../../frappe/roadmap/v0-1/index.md) (22.10.2026), damit Projekte und Warenwirtschaft sie mitnutzen | ○ |
| Dialog „ERPNext installieren“ neben „Vorhandenes verbinden“; Fortschritt als Aufgabe | ○ |
| Installation über Libre Workspace aus der Vorlage, mit Nacharbeit und OIDC-Client ([Libre Workspace 0.2](../../../libreworkspace/roadmap/v0-2/index.md#app-aus-einer-vorlage-installieren)) | ○ |
| Demo: ERPNext mit Demo-Daten auf dem Libre Workspace der Entwicklung installiert, Buchhaltung zeigt Kunden und Rechnungen, Absprung meldet ohne Passwort an | ○ |

**Fertig, wenn** auf einem frischen Libre Workspace ein Knopf ERPNext mit Demo-Daten installiert,
die Buchhaltung danach ohne weitere Handgriffe Kunden und offene Posten zeigt und „In ERPNext
öffnen“ ohne Passwort auf dem richtigen Beleg landet.

## Offen

- **Welche Branche zuerst?** Vorschlag: Werkstatt (Fahrzeuge, Aufträge) — siehe
  [ERPNext anpassen](anpassen.md#branchenpakete).
- **Updates:** Image-Version im Katalog festhalten, Update mit `bench migrate` als Aufgabe mit
  Rückweg (Sicherung vorher).
