# Backend

Django 6.1 und django-ninja, Anmeldung über Session und CSRF, eine Datenbank für
alle Module (heute SQLite). Das Backend kennt kein Modul: die API wird aus einer
Registry gefüllt, bei der sich jedes Modul anmeldet. Das Gegenstück steht im
[Frontend](../frontend/index.md), das Gesamtbild in der [Architektur](../architektur.md).

Der Core liegt in `core/backend/` (`config`, `database`, `accounts`, `registry`, `installer`,
`platform`), „Skript üben" in `modules/scripts/backend/`. Welche Module laufen, sagt
`products/<name>/product.json` — siehe [Ordnerstruktur](../ordnerstruktur.md).

| Seite | Inhalt |
|---|---|
| [Registry und Modulgrenze](registry.md) | Wie sich ein Modul anmeldet, wie das Produkt es einschaltet, und was vom Plugin-Vertrag schon steht |
| [Datenmodell](datenmodell.md) | `Owned`, `/api/db/<tabelle>`, Dateien |
| [Einstellungen und Sicherung](einstellungen-und-sicherung.md) | `/api/settings`, `ModuleSettings`, der Sicherungsrahmen, Konto und Passwort |
| [Ereignisse und Webhooks](ereignisse.md) | `register_event`, `emit`, Abonnements, Zustellung mit Unterschrift |
| [Entwicklung](entwicklung.md) | Prüfen und ausliefern |

Hier steht nur der Core. Tabellen und Endpunkte eines Moduls stehen beim Modul unter
[Module](../module/index.md).

## Hinten: eine API-Instanz, gefüllt aus einer Registry

[`core/backend/config/urls.py`](../../core/backend/config/urls.py) kennt zwei Dinge:
`/admin/` und `/api/`. Seitenrouten gibt es nicht — das Frontend liegt als statische
Dateien beim Proxy. [`core/backend/platform/api.py`](../../core/backend/platform/api.py) baut die eine `NinjaAPI`
mit `auth=django_auth`, hängt die Plattform-Router ein und läuft dann über
`ROUTERS`. Eine Schleife statt einer handgeschriebenen Liste — das ist der
Unterschied zwischen „ein zweites Modul geht" und „ein zweites Modul muss diese
Datei ändern".
