# Anmeldung über Libre Workspace

WebSuite meldet Benutzer mit ihrem Konto aus Libre Workspace an. Die Technik dahinter – OIDC mit
jedem Anbieter, Konten, Gruppen, frische Anmeldung – ist die des Core:
[Anmeldung über OIDC](../backend/anmeldung.md). Hier steht, was WebSuite dafür festlegt und wie der
Client in Libre Workspace entsteht.

## Was WebSuite vorgibt

In `products/websuite/product.json`, Abschnitt `oidc` – die Umgebung (`MODULSTACK_OIDC_*`) geht vor:

| Feld | Wert | Wirkung |
|---|---|---|
| `name` | `Libre Workspace` | `{oidc}` in den Texten: „Mit Libre Workspace anmelden“, „Gruppe aus Libre Workspace“ |
| `scopes` | `openid profile email groups admin` | `groups` und `admin` sind Scopes von Libre Workspace |
| `admin_group` | `admin` | wer in dieser Gruppe ist, wird Administrator |

## Den Client anlegen

`get.sh` und `setup-modulstack` legen ihn bei der Installation selbst an
([WebSuite installieren](installation.md)). Von Hand, genauso wie für Nextcloud – an Libre
Workspace selbst ändert sich dabei nichts:

```bash
libre-workspace-add-oidc-client "WebSuite" modulstack "<geheimnis>" \
  "https://websuite.<domain>/api/auth/oidc/callback"
```

Dann `MODULSTACK_OIDC_ISSUER=https://portal.<domain>/openid`, `…_CLIENT_ID` und
`…_CLIENT_SECRET` in `/etc/modulstack/modulstack.env`. Libre Workspace leitet den Issuer aus der
Adresse ab, unter der es gefragt wird – deshalb die öffentliche Adresse des Portals, nicht
`localhost`.

Libre Workspace nutzt bei `tls internal` die Zertifizierungsstelle seines Caddy; der Server
vertraut ihr über `/usr/local/share/ca-certificates`, `MODULSTACK_OIDC_CA_BUNDLE` braucht es dann
nicht.
