# Libre Workspace 0.4 — Verwaltung

**Status:** 🚧 Benutzer, Gruppen und Sicherungen gebaut. Braucht [Core 1.3](../../../../roadmap/v1-3/index.md#rollen-und-gruppen):
Rollen und Gruppen.

Was im Admin-Portal von WebSuite noch Platzhalter ist: **Benutzer**, **Gruppen**,
**Backups**, Dateiimport und -export. Die Erweiterung bekommt dafür Endpunkte auf Basis der
Bibliotheken von Libre Workspace; geändert wird dort nichts.

**Sicherungen** unter Server → Sicherungen: Übersicht, durchsuchen, herunterladen, zurückholen —
nur für Administratoren. Plan: [Sicherungen in der WebSuite](sicherungen.md).

**Backup vor Update** (aus WebSuite 0.7): vor „Aktualisieren“ und „Neu bauen“ ein
Borg-Snapshot von `/root/<id>`, dazu die Aktion „Zurückholen“ — ein misslungenes Update lässt
sich auf den vorigen Stand zurückdrehen.

## Benutzer und Gruppen

Unter Server → Verwaltung statt des Links ins Portal:

- **Benutzer:** Liste mit Suche, anlegen (Benutzername, Passwort, Name, E-Mail, Administrator,
  Benutzerverwaltung, Gruppen; Standardgruppen vorausgewählt), bearbeiten samt Anzeigename und
  „Aktiv“, Passwort setzen, löschen.
- **Gruppen:** Liste mit Zahl der Mitglieder, anlegen, Beschreibung und Standardgruppe ändern,
  Mitglieder wählen, löschen.
- **Erweiterung** (`server/websuite/api/views_idm.py`): Endpunkte `users/`, `users/<cn>/`,
  `users/<cn>/password/`, `users/<cn>/groups/`, `groups/`, `groups/<cn>/`,
  `groups/<cn>/members/`. Sie rufen `idm.ldap` auf und tun, was das Portal drumherum tut
  (zweite Faktoren zurücksetzen, veralteten Django-Benutzer löschen, KI-Stufe aufräumen).
  Mitglieder werden über den ganzen DN verglichen, nicht als Teilstring wie in
  `is_user_in_group`.
- **Linux-Passwort ohne Shell:** Libre Workspace setzt es mit
  `os.system(f"echo \"{username}:{new_password}\" | chpasswd")`; ein Passwort mit `"`, `$`
  oder Backtick liefe als root. Die Erweiterung gibt `chpasswd` die Zeile über stdin. Als
  Vorschlag an Upstream notiert.

✅ **Gebaut** (18.10.2026), Tests in `tests/test_idm.py`. **Offen:** Probe gegen die VM
(anlegen, ändern, Passwort, Gruppen, löschen) und das Willkommens-Mail beim Anlegen.


## Einstellungen der Sicherung

Neu (20.10.2026, aus dem [Abgleich mit dem Portal](../abgleich.md)). Die Seite
[Sicherungen](sicherungen.md) zeigt und durchsucht die Sicherung; einrichten geht heute nur im
Portal (`/unix/backup_settings`).

| Punkt | Status |
|---|---|
| Sicherung einrichten und ändern: an/aus, Repository, Verschlüsselung, Passphrase (verdeckt), Uhrzeit, Aufräumen, behalten täglich/wöchentlich/monatlich, „auf Synology“, eigene Borg-Optionen – über `unix.set_value` wie das Portal | ○ |
| Assistent „Sicherung per SSH“ (Storage Box): öffentlicher Schlüssel des Servers zum Kopieren, Port, Benutzer, Host, Pfad, Passphrase; danach Repository anlegen (`setup_automatic_ssh_backup`) und die Passphrase-Datei in `/tmp` löschen | ○ |
| Schlüssel der Sicherung (`BORG_KEY`) ansehen und herunterladen – nur nach erneuter Anmeldung, im Protokoll | ○ |
| Weitere Sicherungen an andere Ziele (`additional_backup_configurations`): anlegen, entfernen, je mit Stand und Durchsuchen | ○ |
| Suche über mehrere Sicherungen; Größe der Sicherung am Ziel | ○ |

## Mehr an Benutzern und Gruppen

| Punkt | Status |
|---|---|
| Benutzer sperren und entsperren, „Benutzerverwaltung“, KI-Stufe, persönliches Mailkonto | ○ |
| Willkommens-Mail senden, zweiten Faktor zurücksetzen | ○ |
| Als Benutzer anmelden (`impersonate_user`) – nur Administratoren, mit erneuter Anmeldung, im Protokoll | ○ |
| **OIDC-Clients:** Liste, anlegen, ändern, löschen (Name, Typ, Antworttypen, Weiterleitungen, ID, Geheimnis, Algorithmus, Zustimmung) | ○ |
| **API-Schlüssel von Libre Workspace:** Liste, anlegen (Name, Ablauf, Rechte), Details, löschen | ○ |
