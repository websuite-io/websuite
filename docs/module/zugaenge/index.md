# Zugänge der Kunden

**Aktuelle Version:** v0.1.0 (Beta)

**Status:** 🚧 in Arbeit (gewünscht am 20.10.2026) · **Art:** App · **Repository:** im Core-Repository, eigenes folgt

Zwei Aufgaben rund um Zugangsdaten, beide mit **Vaultwarden** als Anbieter (über Libre Workspace
installierbar) — die WebSuite selbst speichert keine Passwörter:

- **Sicher teilen:** Zugangsdaten an einen Kunden oder Kollegen schicken, ohne sie in eine Mail
  zu schreiben — als *Send* von Vaultwarden: Ende-zu-Ende-verschlüsselt, optional mit Passwort,
  mit Ablaufdatum, automatischer Löschung und begrenzter Zahl von Abrufen. Der Schlüssel steht im
  Link hinter dem `#` und erreicht keinen Server.
- **Tresor:** WordPress-, Hosting-, DNS- und Mail-Zugänge je Kunde — nur für berechtigte
  Mitarbeiter, jeder Zugriff im Protokoll; „Zugänge dieser Firma“ an der Organisation und an der
  Webseite.

Vaultwarden ist eine **Erweiterung** des Moduls (`zugaenge.vaultwarden`); ohne sie zeigt das
Modul, dass kein Tresor eingeschaltet ist. Wer das Modul sieht, legt die Freigabe fest
(Vorgabe: nur Administratoren; Einstellungen → Gruppen).

## Seiten

| Seite | Was |
|---|---|
| `/zugaenge` | **Sicher teilen**: Platz `zugaenge.share`; mit Vaultwarden „Neues Send“ (öffnet `<vaultwarden>/#/sends` im Fenster) und „Vaultwarden öffnen“ |
| `/zugaenge/einstellungen` | Erweiterungen schalten; Vaultwarden: welche Verbindung, Vaultwarden auf diesem Server mit „Verbinden“ |

## Vaultwarden einrichten

1. Einstellungen → Verbindungen → Vaultwarden: Adresse eintragen (der Test fragt `/api/config`).
2. Zugänge → Einstellungen: die Verbindung wählen (Administrator, frisch angemeldet).
3. Damit die Sends **im Fenster** erscheinen, muss Vaultwarden das Einrahmen erlauben:
   `ALLOWED_IFRAME_ANCESTORS=https://<adresse-der-websuite>` in seiner Umgebung. Ohne das bleibt
   das Fenster leer; ein Klick auf den Titel öffnet Vaultwarden dann in einem neuen Tab.

Gespeichert wird nur, welche Verbindung gilt (`zugaenge_vaultwarden_vaultwardensettings`) — kein
Passwort, kein Send, kein Link. Endpunkte: `GET|PUT /api/zugaenge/vaultwarden/settings`,
`GET /api/zugaenge/vaultwarden/found`.

Roadmap: [Zugänge der Kunden](roadmap/index.md).
