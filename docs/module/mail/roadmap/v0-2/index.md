# Mail 0.2 — Alltag

**Status:** 🚧 in Arbeit. Braucht [Mail 0.1](../v0-1/index.md) und Core
[1.3.8](../../../../roadmap/v1-3-8/index.md#anhänge-als-baustein) (Anhänge als Baustein).

Was 0.1 bewusst ausließ - in der Reihenfolge des Nutzens:

| Punkt | Aufwand | Status |
|---|---|---|
| **OAuth für Google und Microsoft** (Gmail, Microsoft 365) statt App-Passwort - Anmeldung über den Anbieter, Token verschlüsselt (`sealed`), Erneuern im Hintergrund | 2 Tage | ○ |
| **Neue Post sofort:** IMAP `IDLE` statt nur Zeitplan, Zahl ungelesener Mails an der Kachel und in der Seitenleiste, gelesen/ungelesen je Konto - braucht einen Dienst, der Verbindungen hält ([unten](#neue-post-sofort-idle)) | 1½ Tage | ○ |
| **HTML-Ansicht sicher:** [`nh3`](https://pypi.org/project/nh3/) im Backend, Anzeige im `iframe` mit `sandbox` und CSP ohne Skripte, Bilder von außen erst auf Klick über einen Proxy ohne Cookies. **Erledigt:** 30.10.2026 - bereinigt beim Abholen und vor dem Zeigen, `iframe` mit `srcdoc` und `sandbox` (ohne `allow-scripts`/`allow-same-origin`), CSP im Dokument; „Bilder laden“ lässt den Server sie holen (`public_only`, begrenzt) und als `data:` einbetten; Links im neuen Tab mit dem Ziel als Tooltip; Umschalter auf Text ([Modulseite](../../index.md#html-ansicht)). Offen: Bilder aus Anhängen (`cid:`) | 1½ Tage | ✅ |
| **Regeln:** „Mails von … an Postfach … → Ticket / Organisation / Gruppe“, Absender ignorieren | 1½ Tage | ○ |
| **Vorlagen und Signaturen** je Postfach und Konto, Platzhalter (Name, Ticketnummer) - geteilt mit den Textbausteinen der Tickets | 1 Tag | ○ |
| **Neue Mail schreiben** (nicht nur antworten), Weiterleiten, Anhänge mitsenden; Empfänger aus dem CRM | 1½ Tage | ○ |
| **Sicherung** des Zwischenstands (Postfächer, Zuordnungen) und **Aufbewahrungsfrist** für abgeholte Mails ([Core 1.3.8](../../../../roadmap/v1-3-8/index.md#aufbewahrungsfristen)) | 1 Tag | ○ |
| **Kontakt als Ziel** (`crm.contact`) neben der Organisation; „an den Kontakt hängen“ | ½ Tag | ○ |
| **Serien** (gleiche Mail an viele) - eher im Modul [Newsletter](../../../newsletter/index.md) | — | ○ |
| **Persönliche Postfächer** je Konto ([Verbindungen je Konto](../../../../roadmap/v1-3/index.md#verbindungen-je-konto)) | 1 Tag | ○ |
| Kachel „Mail“ öffnet wahlweise Nextcloud Mail (Fenster oder Link) | Stunden | ○ |
| Suche über alle Module (`register_search`) für Mails, nur mit `mail.read` — Unterhaltungen nach Betreff und Absender, je Unterhaltung ein Treffer, nur aus der Sitzung (nie mit API-Schlüssel, wie `/api/mail`; dafür `register_search(..., session_only=True)` in [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#suche-über-alle-module)). **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Leistung:** 20 000 Mails im Postfach - Eingang, „Ohne Zuordnung“, Suche und eine Unterhaltung flüssig (`npm run leistung`: Eingang 40 ms, Unterhaltung 3 ms). **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Sicherheit:** zweite Runde des Reviews (30.10.2026) - Absenderadresse nur aus dem rohen Kopf, Mails aus Tausenden Teilen vor dem Lesen gekürzt, eine Mail, an der der Abruf scheitert, hält das Postfach nicht mehr fest, Zuordnungen nur sichtbar, wenn das Konto das Ziel sieht. **Erledigt:** 30.10.2026. Dazu, ebenfalls 30.10.2026 erledigt: Kennung des eigenen Mailservers in `Authentication-Results` je Postfach (nur sie zählt, *Wenn der Server prüft* wird dann *Immer*), Grenze je Postfach und Tag (Bytes, Rest am nächsten Tag), Frist für den ganzen Abruf (90 s) und das Senden (60 s), Sende-Bremse gezählt und eingetragen unter Sperre vor dem Senden | ½ Tag | ✅ |
| **Sicherheitsreview der HTML-Ansicht**: Bereinigung (Tags, Attribute, Stile, Adressen), Abschottung im `iframe`, „Bilder laden“ über den Server (nur Ziele im Internet, Umleitungen, Grenzen, Typ am Inhalt), Rechte. **Erledigt:** 30.10.2026 - ohne Fund | Stunden | ✅ |
| **Ändern aus der App:** Antworten, Zuordnen, Postfächer und die Wahl der Postfächer in `tickets.mail` schickten das CSRF-Zeichen nicht mit - der Server lehnte sie im Browser ab (die Tests mit Djangos Test-Client merkten es nicht). **Erledigt:** 30.10.2026 | Stunden | ✅ |
| Tests gegen Dovecot (Libre Workspace) mit Mailpit für SMTP | 1 Tag | 🚧 gegen GreenMail ✅ 29.10.2026 (IMAP und SMTP über TLS, `npm run test:mail`, über `fetch_mailbox` in `public/`); gegen Dovecot von Libre Workspace offen |

Geprüft beim Bau der HTML-Ansicht (30.10.2026), was Erweiterung werden sollte: HTML-Ansicht, Grenzen und
Fristen braucht jedes Postfach - sie bleiben im Modul. Kandidaten für Erweiterungen bleiben „Regeln“, „Vorlagen
und Signaturen“ und die Kachel für Nextcloud Mail.

## Neue Post sofort (IDLE)

**Stand 30.10.2026: zurückgestellt, bis es einen Dienst gibt, der Verbindungen hält.** IMAP `IDLE` heißt:
je Postfach eine Verbindung, die offen bleibt und auf „neue Mail“ wartet. Das passt nicht in das Modell des
Core - Zeitpläne laufen kurz (`run_due`, jede Minute) in einem Prozess, der danach endet; die Worker von
gunicorn beantworten Anfragen und dürfen nicht minutenlang warten. Ein Thread in gunicorn liefe in jedem
der drei Worker und stürbe mit ihm.

Was es dafür braucht - ein Punkt für die Roadmap des Core: **Dienste mit langer Laufzeit** für Module
(`register_service`, eigene systemd-Einheit bzw. eigener Container, Neustart bei Absturz, Abschalten mit dem
Modul, Frist und Speichergrenze). Mail würde dort je aktivem Postfach `IDLE` halten (höchstens 29 Minuten,
RFC 2177, dann neu), bei „EXISTS“ `fetch_mailbox` aufrufen und sonst nichts tun - der Abruf bleibt derselbe.
Bis dahin: Abstand des Abrufs unter Mail → Einstellungen (ab 1 Minute).

