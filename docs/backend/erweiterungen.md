# Erweiterungen des Core

Der Core ist gebaut **wie ein Modul**: ein fester Teil, den jede App braucht, und Erweiterungen,
die man einschaltet ([Core und WebSuite trennen](../roadmap/v1-3-2/core-und-websuite.md#core-erweiterungen-module)).
Sie liegen unter `core/extensions/<name>/`, heißen `core.<name>`, sind von Haus aus an und lassen
sich unter Einstellungen → Module und Apps → „Erweiterungen des Core“ ausschalten. Wie
Erweiterungen von Modulen aufgebaut sind, gilt hier genauso ([Funktionen als
Erweiterungen](../konzept/erweiterungen.md)) – mit dem Core als „Modul“.

## Die Erweiterungen

| Kennung | Was | Aus heißt | Seite |
|---|---|---|---|
| `core.api_keys` | Schlüssel für eigene Skripte und Programme | kein Schlüssel gilt, auch kein ausgestellter; widerrufen geht weiter | [Schnittstellen](schnittstellen.md) |
| `core.mcp` | KI-Assistenten über MCP, Anmeldung per OAuth | `/mcp` und `/oauth/…` 404, kein OAuth-Token gilt | [Schnittstellen](schnittstellen.md#mcp) |
| `core.oidc` | Anmeldung über einen OIDC-Anbieter | kein Knopf, Wege 404, Passwort bleibt | [Anmeldung über OIDC](anmeldung.md) |
| `core.updates` | Kanal und Updates aus Einstellungen → Über | keine Updates aus der App | [Betrieb](betrieb.md#update-kanäle) |
| `core.webhooks` | Ereignisse an andere Programme | nichts geht hinaus, Abonnements bleiben | [Ereignisse und Webhooks](ereignisse.md) |

Jede hat einen Test „aus heißt aus“, der abschaltet und zeigt, dass nichts mehr läuft.

## Plätze im Core

Eine Erweiterung tut alles selbst; der Core bietet ihr dafür **Plätze**, statt sie zu kennen. Er
importiert nie aus ihr (`check-layers.mjs`, `test_layers.py`).

| Platz | Wofür | Genutzt von |
|---|---|---|
| `register_router(…, session_only=True)` | Endpunkte, die kein Schlüssel erreicht | `core.updates`, `core.webhooks`, `core.api_keys` |
| `register_urls` | Adressen außerhalb von `/api` | `core.mcp` |
| `register_login_provider` | ein Anmeldedienst für Anmelde- und Freigabeseite | `core.oidc` |
| `register_access_kind` | welche Art von Zugang (`key`, `oauth`) gilt | `core.api_keys`, `core.mcp` |
| `register_event_handler` | jedes Ereignis im eigenen Prozess empfangen | `core.webhooks` |
| `register_schedule(…, module=…)` | Zeitpläne, die mit der Erweiterung ruhen | `core.updates`, `core.webhooks` |
| `<Contributions name="core.settings.…">` | Abschnitte in den Einstellungen (`interfaces`, `connections`, `updates`) | alle mit Oberfläche |

**Was bleibt im Core,** auch wenn eine Erweiterung aus ist: die Tabellen (Schlüssel, Abonnements,
Konten vom Anbieter), was Module brauchen (`events.subscribe`, Ereignisse, die Liste der eigenen
Zugänge und das Widerrufen), und alles, was schützt.

## Ein Modul setzt eine Erweiterung des Core voraus

`depends_on` in `module.json` oder `extension.json` darf `core.<name>` nennen –
`automationen.n8n` braucht `core.webhooks` und `core.api_keys`. Da ist sie, wenn ihr Ordner liegt;
ist sie aus, ruht, wer sie nennt, und ausschalten geht erst, wenn nichts Eingeschaltetes sie mehr
nennt ([Module verwalten](module-verwalten.md)).
