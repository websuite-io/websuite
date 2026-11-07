# VPN 0.1 — NetBird

**Status:** ○ geplant. Gewünscht am 20.10.2026. Braucht Core 1.3
([Verbindungen](../../../../backend/verbindungen.md),
[Rechte der Module](../../../../roadmap/v1-3/index.md#rechte-der-module)) und NetBird, installiert
über Libre Workspace auf demselben Server.

| Punkt | Status |
|---|---|
| Modul `modules/vpn/` und Erweiterung `vpn.netbird`; Verbindungsart `netbird` (Adresse der Management-API, Zugangsschlüssel) mit Prüfung | ○ |
| NetBird über Libre Workspace installieren (Katalog von Libre Workspace oder eigene App aus Compose), danach die Verbindung anlegen | ○ |
| Seite „Geräte“: Peers mit Zustand, Gerät hinzufügen (Setup-Key, QR-Code), entfernen | ○ |
| Recht „VPN nutzen“ → Gruppen und Richtlinien in NetBird, abgeglichen beim Ändern der Rechte | ○ |
| Server als Peer, VPN-Adresse und Bereich für das Modul Server | ○ |
| Split-DNS: Nameserver-Gruppe in NetBird für die eigene Domain, Einträge mit VPN-Adresse im DNS des Servers | ○ |

**Fertig, wenn** ein Konto mit dem Recht „VPN nutzen“ sein Handy per QR-Code ins VPN bringt und
dort `wordpress.<domain>` über die VPN-Adresse des Servers erreicht.

## Offen

- Ob der DNS von Libre Workspace (Samba) dafür taugt oder ein eigener DNS-Container kommt — wird
  auf dem Server geprüft.
