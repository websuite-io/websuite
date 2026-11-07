# Fehler melden

Ein Knopf **„Fehler melden“** im Kontomenü (und im Menü „Support“ des Desktops), damit Nutzer
einen Fehler melden können, ohne zu wissen, wohin.

## Was der Nutzer sieht

Ein Dialog: **Was ist passiert?**, **Was hast du erwartet?**, ein Bildschirmfoto auf Wunsch.
Aufklappbar steht, **was automatisch mitgeht** — man sieht es, bevor man absendet:

| Angabe | Woher |
|---|---|
| Seite | Adresse samt Abfrage |
| Versionen | Core und jedes Modul (`/api/info`) |
| Browser, Sprache, Fenstergröße | der Browser |
| letzte Fehler | die letzten zehn Fehlermeldungen der Seite (`errorLog.ts`, nur Texte) |

Nie Daten aus Tabellen oder Formularen, nie Zugangsdaten. Am Server fällt jede andere Angabe
heraus (`CONTEXT_KEYS`). Sicherheitslücken gehören nicht hierher; der Dialog verweist auf den
Meldeweg ([Core 1.1](../roadmap/v1-1/index.md#offener-quellcode-sicher-betrieben)).

## Wo die Meldungen landen

- **Immer** in der Datenbank (`core.BugReport`); Admins sehen sie unter **Einstellungen →
  Fehlermeldungen**, mit Bildschirmfoto und Angaben, und markieren sie als erledigt.
- **Zusätzlich per E-Mail**, wenn ein Admin dort eine Adresse einträgt **und** ein SMTP-Server
  eingestellt ist:

| Umgebung | Bedeutung |
|---|---|
| `MODULSTACK_SMTP_HOST` | ohne: es geht keine E-Mail hinaus |
| `MODULSTACK_SMTP_PORT` | Vorgabe 587 |
| `MODULSTACK_SMTP_USER`, `MODULSTACK_SMTP_PASSWORD` | Anmeldung am Server |
| `MODULSTACK_SMTP_TLS` | `0` schaltet TLS ab |
| `MODULSTACK_SMTP_FROM` | Absender |

Ob die E-Mail ging, steht an der Meldung (`delivered`). Eine kaputte E-Mail verliert die
Meldung nicht.

## Teile

| Wo | Was |
|---|---|
| `core/backend/platform/bugreport_api.py` | `/api/bugreports` — melden (alle), `mine`, lesen/erledigen/Zustellung (Admins), Bildschirmfoto |
| `core/frontend/platform/bugreport/` | Dialog, Zustand, Fehlerprotokoll der Seite, Einstellungsreiter |

Tests: `core/backend/platform/test_bugreports.py`. Bildschirmfotos nur PNG, JPEG, WebP (am
Inhalt erkannt), höchstens 5 MB, zu sehen nur für Admins und den, der gemeldet hat.

Später: als Issue in Forgejo/GitHub oder als Ticket, sobald es das
[Ticket-Modul](../module/tickets/index.md) gibt; „Meine Meldungen“ unter Einstellungen → Über.
