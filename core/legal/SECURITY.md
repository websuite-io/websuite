# Sicherheitslücken melden

Danke, dass du hilfst, modulstack.app sicher zu halten. *English below.*

## Bitte nicht öffentlich

Melde eine Lücke **nicht** als Issue, Pull Request, im Forum oder in einem Chat. Der Code ist
öffentlich, und jede Installation wäre angreifbar, bis ein Update draußen ist.

**Schreib stattdessen an [security@websuite.io](mailto:security@websuite.io)**, Betreff
„Sicherheit: …“. Nur wir lesen diese Adresse.

Hilfreich sind:

- betroffene Fassung (Version oder Commit, in der App unter Einstellungen → Info) und Modul;
- was ein Angreifer braucht (ohne Anmeldung, Portal-Kunde, Teamkonto, Schlüssel, Admin) und
  was er damit erreicht;
- Schritte zum Nachstellen, gern mit Anfrage oder kurzem Skript;
- ob und wie du genannt werden möchtest.

## Was du von uns erwarten kannst

| Wann | Was |
|---|---|
| innerhalb von **3 Werktagen** | Eingangsbestätigung |
| innerhalb von **10 Werktagen** | Einschätzung: bestätigt oder nicht, Schweregrad, geplanter Weg |
| je nach Schwere | Behebung — kritisch und hoch so schnell wie möglich, Ziel unter 30 Tagen |
| mit dem Update | Hinweis im Fenster „Neu in …“ und in der Roadmap, auf Wunsch mit deinem Namen |

Wir veröffentlichen Einzelheiten erst, wenn ein Update verfügbar ist, und stimmen den Zeitpunkt
mit dir ab — spätestens nach 90 Tagen, außer wir vereinbaren etwas anderes.

## Unterstützte Fassungen

Sicherheits-Updates gibt es für die **aktuelle Version** des Core, über den
normalen Update-Weg (`sudo modulstack-update`). Ältere Versionen bekommen keine eigenen Updates;
bitte zuerst aktualisieren.

## Worum es geht

**Dazu gehören** der Core (`core/`) mit seinen Erweiterungen (`core/extensions/`), das Produkt
`products/starter/` sowie die Skripte zum Installieren und Aktualisieren (`core/deploy/`).
Lücken in einem Modul der WebSuite meldest du an dieselbe Adresse.

**Nicht dazu gehören** Lücken in fremder Software, die eine App auf modulstack.app anbindet — etwa
Libre Workspace, n8n, NocoDB, Nextcloud oder Frappe. Bitte meldet sie dort. Ebenso nicht: eine
einzelne Installation, die ihr Betreiber unsicher eingerichtet hat; dann bitte an den Betreiber.

## Faires Testen

Wer in gutem Glauben und nach diesen Regeln sucht und meldet, hat von uns nichts zu befürchten:

- nur an eigenen Installationen oder mit Erlaubnis des Betreibers testen;
- keine fremden Daten ansehen, ändern oder behalten — nur so weit gehen, wie es zum Nachweis
  nötig ist;
- keine Lasttests, kein Spam, kein Social Engineering;
- die Lücke vertraulich behandeln, bis ein Update draußen ist.

Wie wir Sicherheit im Entwurf angehen: [`docs/konzept/sicherheit.md`](docs/konzept/sicherheit.md).

---

## Reporting a vulnerability (English)

Please **do not** open a public issue. Email **[security@websuite.io](mailto:security@websuite.io)**
with the affected version or commit, what an attacker needs and gains, and steps to
reproduce. We acknowledge within 3 business days, assess within 10 business days, and
coordinate disclosure with you once a fix is released (at most 90 days unless agreed
otherwise). Security fixes ship for the current version only. Vulnerabilities in connected
third-party software (Libre Workspace, n8n, NocoDB, Nextcloud, Frappe …) belong upstream.
Good-faith research within the rules above — your own installations, no access to others'
data, no load testing — is welcome.
