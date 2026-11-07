# Demo

**Aktuelle Version:** v0.1.0 (Beta)

Eine zweite Installation zum Vorführen, neben der produktiven: glaubwürdige Beispieldaten in allen
Modulen, Demo-Zugänge und ein Zurücksetzen über Nacht. Gewünscht am 27.10.2026. Der Core stellt die
Grundlage ([Core 1.3.7](../../roadmap/v1-3-7/index.md): `register_demo_data`, `platform/demo.py`); dieses
Modul stellt Konten, Unternehmen, Knöpfe und den Zeitplan.

## Nur auf einer Demo-Instanz

Erzeugen und Zurücksetzen laufen nur, wenn der Server mit `MODULSTACK_DEMO=1` gestartet ist (im
Container `WEBSUITE_DEMO=1`) — keine Einstellung in der Oberfläche. Auf einer produktiven Instanz zeigt
die Seite „Keine Demo-Instanz“, jede Aktion antwortet 403 und der Zeitplan tut nichts. Auf einer Demo
gehen keine Mails und keine Abrufe nach außen
(`WEBSUITE_DEMO_MAIL=1`, `WEBSUITE_DEMO_OUTBOUND=1` erlauben sie).
Einrichtung neben der produktiven: [WebSuite mit Docker](https://forgejo.bit-tag.com/websuite-io/websuite/src/branch/main/products/websuite/docker/README.md).

## Was die Seiten können

- **Übersicht:** Zustand (Demo-Instanz ja/nein, wann zuletzt erzeugt), **Demo-Daten erzeugen**,
  **Alles zurücksetzen**, je Modul ein Punkt mit dem Ergebnis des letzten Laufs, die **Demo-Zugänge**
  (Administrator, Team ohne Adminrecht, drei Zugänge des Kunden-Portals) mit Passwort — nur für
  Administratoren sichtbar.
- **Einstellungen:** **Nachts zurücksetzen** (Stunde, Ortszeit des Servers), **Demo-Zugänge auf der
  Anmeldeseite zeigen** (Steckplatz `login`), die Erweiterungen des Moduls.
- **Hinweis in der Kopfzeile:** „Demo – Daten werden nachts zurückgesetzt“ (Steckplatz `header-start`),
  für jedes Konto.

## Was angelegt wird

Jedes Modul legt nur seine eigenen Daten an (`backend/demo.py`), alles erfunden und mit festem Zufall —
zweimal angelegt, derselbe Bestand; E-Mails nur auf `example.org`/`example.com`.

| Modul | Demo-Daten |
|---|---|
| CRM | 30 Organisationen in allen Status (9 Kunden) auf zwei Unternehmen, Kontakte mit Ansprechpartner, Chronik der letzten 90 Tage |
| Leistungen, Projekte | Produkte und Leistungen, Projekte mit Meilensteinen und Support-Projekte |
| Tickets | Anliegen der Kunden mit Verlauf (öffentlich, intern, Antworten, Status) |
| Kampagnen | Formulare und Einsendungen mit Herkunft |
| KPI, Dashboard | Ereignisse der letzten 90 Tage, vier Auswertungen, ein Board je Konto |
| Automationen, Skripte | Regeln (alle aus, damit nichts nach außen geht); je Konto ein Telefonskript mit Verzweigung und ein Videoskript (zwei Arten zum Zeigen, zusammen vier) |
| Kunden-Portal | Zugang je Demo-Unternehmen (`kunde-demo`, `it-demo`, `kunde-nord`), Anliegen, Projekte, Rechnungen, Antworten der KI für Kunden |

## Sicherheit

Anlegen und Zurücksetzen nur für Administratoren, nur mit Sitzung (nie mit API-Schlüssel) und frischer
Anmeldung. Die Passwörter der Demo-Konten entstehen zufällig beim ersten Erzeugen (oder
`MODULSTACK_DEMO_PASSWORD`), nie fest im Code. Zugänge auf der Anmeldeseite zeigt der Server nur auf einer
Demo-Instanz **und** mit eingeschaltetem Schalter — und dort nur Team und Kunden-Portal, **nie den
Demo-Admin**; den gibt der Betreiber nur bewusst weiter (Übersicht der Demo).

**Der Betreiber legt sich ein eigenes Konto an:** `createsuperuser` (im Container
`entrypoint.sh manage createsuperuser`). Nur dieses Konto richtet die Demo ein. Auf einer Demo-Instanz
ist jedes andere neue Konto ein **Demo-Konto** (Core 1.3.7, `DemoAccount`) — auch der Demo-Admin und
jedes Konto, das ein Besucher anlegt. Demo-Konten dürfen alles ansehen, aber nur in den Daten der Module
schreiben. Nicht erlaubt sind:

- API-Schlüssel, Verbindungen, Webhooks, eigene Links, Gruppen und Konten,
- Module installieren, hochladen, aktualisieren, an- oder abschalten, Store und Updates,
- Unternehmen (Portal-Adresse, Absender, Logo), Anmeldedienst, Zusatzfelder, eigene Tabellen, Begriffe,
- eine Sicherung zurückspielen, das eigene Passwort ändern, die Einstellungen der Demo,
- die Django-Verwaltung (`/admin`), MCP und alles, was sonst eine frische Anmeldung verlangt.

Was ein Besucher trotzdem hinterlässt, räumt **Alles zurücksetzen** (auch nachts) weg: Konten von
Besuchern, Schlüssel und Sitzungen der Demo-Konten, deren Einstellungen, Ansichten, Links und Gruppen,
Webhooks, Zusatzfelder, eigene Tabellen, die Einstellungen der Unternehmen, hochgeladene Dateien und den
Stand der Module (an/aus, wie beim letzten Anlegen durch den Betreiber). Das Konto des Betreibers bleibt
unberührt. Auf einer Demo-Instanz keine echten Zugangsdaten hinterlegen — der Demo-Admin sieht die
Einstellungen.

Was geplant ist: [Roadmap](roadmap/index.md).
