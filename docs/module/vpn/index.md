# VPN

**Aktuelle Version:** — (noch kein Code)

**Status:** ○ geplant (gewünscht am 20.10.2026) · **Art:** App · **Repository:** eigenes, sobald es Code gibt

**Das Modul heißt nach seiner Aufgabe: VPN.** NetBird ist der erste Anbieter, als Erweiterung
`vpn.netbird`, nach dem Plan [Module für Aufgaben, Apps als Anbieter](../../roadmap/v1-3/anbieter.md).
**Installiert wird NetBird über Libre Workspace** (Management, Signal, Relay und Dashboard auf
demselben Server). **Eingerichtet und gesteuert wird es aus der WebSuite**, über die REST-API von
NetBird mit einem Zugangsschlüssel.

## Was dazugehört

- **Geräte:** Liste der Peers mit Zustand (Punkt mit Tooltip), Name, Konto, zuletzt gesehen.
  Gerät hinzufügen: Setup-Key mit Ablauf und QR-Code bzw. Link zur App; Gerät entfernen.
- **Wer darf ins VPN:** über die [Rechte der Module](../../roadmap/v1-3/index.md#rechte-der-module)
  (Recht „VPN nutzen“), vergeben unter Einstellungen → Gruppen. Daraus macht das Modul Gruppen
  und Richtlinien in NetBird.
- **Der Server im VPN:** Der Libre-Workspace-Server ist selbst ein Peer. Das Modul kennt seine
  VPN-Adresse und den Adressbereich (Standard `100.64.0.0/10`).
- **Split-DNS:** Eine Nameserver-Gruppe in NetBird schickt Anfragen für die eigene Domain an den
  DNS auf dem Server, der Geräten im VPN die VPN-Adresse liefert. Zuerst geprüft wird der DNS von
  Libre Workspace (Samba, `libre-workspace-register-domain`), sonst ein kleiner DNS-Container.
- **Für das Modul Server:** Bereich und DNS-Einträge für die Erreichbarkeit „nur über VPN“
  ([Libre Workspace 0.6](../libreworkspace/roadmap/v0-6/index.md)).

## Offen

- Gibt es neben NetBird einen zweiten Anbieter (WireGuard pur, Tailscale/Headscale)?
- Anmeldung im NetBird-Dashboard und in der App per OIDC über Libre Workspace, damit Konten nicht
  doppelt gepflegt werden?

Was geplant ist: [Roadmap](roadmap/index.md).
