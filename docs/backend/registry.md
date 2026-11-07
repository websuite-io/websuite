# Registry und Modulgrenze

![Die Modulgrenze: Core, Modul und der Plugin-Vertrag](diagrams/2-modulgrenze.drawio.svg)

Die eine Regel, aus der sich der Rest ergibt: **die Plattform kennt ihre Module
nicht, die Module melden sich bei ihr.**

Hinten passiert das in `AppConfig.ready()`
([`modules/scripts/backend/apps.py`](../../modules/scripts/backend/apps.py)). Django ruft es genau einmal, nach
dem Laden aller Modelle und vor der ersten Anfrage — früher gäbe es die Modelle noch
nicht, später wäre die API schon gebaut. Das Modul trägt dort seine Tabellen, seine
Router und seinen Sicherungsbeitrag in [`core/backend/registry/__init__.py`](../../core/backend/registry/__init__.py)
ein. Doppelte Namen scheitern laut (`RegistryError`) statt still zu gewinnen: zwei
Module mit derselben Kennung wären zwei Module, die sich dieselben Tabellen und
dieselbe URL teilen.

Wie sich dasselbe Modul vorne anmeldet, steht unter
[Module anmelden](../frontend/module.md).

## Welche Module laufen

Nicht `INSTALLED_APPS` entscheidet, sondern das Produkt.
[`activation.py`](../../core/backend/registry/activation.py) liest
`products/<MODULSTACK_PRODUCT>/product.json` und je Modul `modules/<name>/module.json`,
**während** `settings.py` geladen wird — also bevor es eine App-Registry gibt, und deshalb
ohne Django. Geprüft wird:

- der Name: Kleinbuchstaben, Ziffern, `_` — er ist zugleich Teil des Importpfads, und der
  Ordnername muss ihm entsprechen;
- `requires_core` gegen `core/core.json` (`>=0.7,<1.0`; nur `>=`, `<=`, `>`, `<`, `==`) — **hart**:
  passt es nicht, startet die App nicht;
- `tested_core` (und bei Erweiterungen `tested_module`), wenn angegeben: eine Version `1.7.0`, die
  höchste, auf der getestet wurde — **weich**: läuft ein neuerer Core, zeigen Info und Store
  „Nicht getestet mit diesem Core“ ([Einzel-Updates](../roadmap/v1-3-2/einzel-updates.md));
- `stage`: `release` (Vorgabe), `beta` oder `alpha`;
- bei Erweiterungen `demo_only`: `true` oder `false` — mit `true` gibt es sie nur auf einer
  Demo (`MODULSTACK_DEMO=1`); sonst ist sie aus und fehlt in den Listen
  ([Funktionen als Erweiterungen](../konzept/erweiterungen.md#eine-erweiterung-bauen));
- `depends_on` gegen die aktiven Module, und dass sie keinen Kreis bilden;
- dass `extensions` leer ist — es gibt noch keinen Lader, und eine Liste, die still nichts
  bewirkt, wäre eine Zusage, die nicht gilt.

Danach hängen die Module, Abhängigkeiten zuerst, als `modules.<name>.backend` an
`INSTALLED_APPS`. Passt etwas nicht, wirft `settings.py` `ImproperlyConfigured` mit dem
Grund — die App startet nicht, statt halb.

## Seiten ohne Anmeldung

Alles unter `/api` verlangt eine Anmeldung, ausser `/api/health`, `/api/auth/login`,
`/api/auth/config` und der Anmeldung über OIDC. Ein Modul darf weitere Endpunkte öffnen,
etwa die Einrichtung, solange der Server noch unkonfiguriert ist. Dafür braucht es zwei
Angaben:

```python
# modules/<name>/backend/apps.py, in ready()
register_router("/<name>/setup", setup_router, module="<name>", public=True)
```

```json
// modules/<name>/module.json
"permissions": ["public"]
```

- **Ohne `public` in `module.json` startet der Server nicht** (`RegistryError` in
  [`api.py`](../../core/backend/platform/api.py)). Installer und Store zeigen die
  Berechtigung als „Seiten ohne Anmeldung".
- Die Endpunkte setzen selbst `auth=None` (django-ninja). Was sie prüfen, etwa den
  Setup-Code und ob der Server schon eingerichtet ist, ist Sache des Moduls.
- **Die Tür** ([`module_gate.py`](../../core/backend/platform/module_gate.py)) lässt einen
  öffentlichen Router ohne Gruppenfreigabe durch, ein abgeschaltetes Modul bleibt aber zu
  (404). Weil django-ninja CSRF nur zusammen mit der Sitzung prüft, prüft die Tür es für
  jede schreibende Anfrage selbst (403) und setzt bei jedem Lesen den Keks `csrftoken`. Ein
  Programm mit Schlüssel kommt also nicht an schreibende öffentliche Endpunkte. Die sind für
  den Browser gedacht.
- Der längste Präfix gewinnt: `/<name>/setup` ist offen, `/<name>` daneben bleibt
  geschlossen.

### Webhooks

Ruft ein anderer Server an (OpnForm, NocoDB …), gibt es weder Keks noch CSRF-Zeichen. Dafür:

```python
register_router("/<name>/hook", hook_router, module="<name>", public=True, webhook=True)
```

Die Tür prüft dann kein CSRF. Der Endpunkt muss den Aufrufer selbst ausweisen — ein
zufälliger Schlüssel in der Adresse, wenn möglich eine Signatur (HMAC) — und darf sich nie auf
`request.user` verlassen. Ein Webhook ohne `public=True` scheitert beim Anmelden. Beispiel:
`modules/kampagnen/backend/api.py`.

Für Einsendungen von Formularen der Webseite (OpnForm) gibt es Bausteine in
`platform/webforms.py`: `signature_ok` prüft die Signatur, `parse` liest den Rumpf als JSON und
meldet zu tief Verschachteltes als `ValueError` (Antwort 400 statt Fehler 500), `text` liest einen
Feldwert in fester Rechenzeit (eine Mehrfachauswahl als flache Liste, Verschachteltes zählt nicht),
`fields` macht daraus `{Feldname: Wert}`. Tickets und Kampagnen nutzen sie; ein neues Modul, das
Einsendungen annimmt, nimmt dieselben.

Vorne gehört dazu `public` in `register()`, siehe
[Module anmelden](../frontend/module.md#seiten-ohne-anmeldung).

## Wer ein Modul sieht

Ohne Eintrag in der Freigabe (`DATA_DIR/module_access.json`, Einstellungen → Module) gilt die
Vorgabe des Moduls aus `module.json`:

```json
"access": "admin"
```

`all` (ohne Angabe) heisst alle Angemeldeten, `admin` nur Administratoren — so steht es beim
Server, der als root auf dem Server von Libre Workspace arbeitet. Der Dialog „Freigabe“ bietet
**Alle**, **Nur Administratoren** und **Bestimmte Gruppen**; gespeichert werden Gruppen oder einer
der Merker `*` (alle) und `@admin` (nur Administratoren), damit sich die Vorgabe in beide
Richtungen überschreiben lässt. Administratoren sehen immer alles.

Braucht jedes Konto trotzdem ein kleines Stück eines gesperrten Moduls — etwa die Symbole der
App-Kacheln von Libre Workspace —, meldet das Modul dafür einen eigenen Router an:

```python
register_router("/libreworkspace-icons", icons_router, module="libreworkspace", everyone=True)
```

Er verlangt die Anmeldung, folgt aber nicht der Freigabe; abgeschaltet ist er trotzdem zu. Ohne
Anmeldung und ohne Schlüssel lässt die Tür eine Anfrage an ein gesperrtes Modul zur
Anmeldeprüfung durch (401, die Seite leitet zur Anmeldung); mit Schlüssel bleibt sie hängen (403).

## Signale von Modulen und Erweiterungen

Module und Erweiterungen hängen Empfänger nie mit `.connect(` an ein Django-Signal, sondern über
`connect_receiver` ([`registry/__init__.py`](../../core/backend/registry/__init__.py)):

```python
# in ready()
connect_receiver(ticket_event_created, on_event, module="tickets.mail", dispatch_uid="tickets_mail_event")
connect_receiver(post_delete, remove_file, module="projekte.bausteine",
                 dispatch_uid="projekte_bausteine_remove_file", cleanup=True)
```

- Verbunden wird immer; der Empfänger läuft nur, solange `module` an ist (`state.is_enabled`) —
  „aus heißt aus“ ohne Neustart.
- **`cleanup=True`** lässt ihn auch bei „aus“ laufen, solange das Modul installiert ist
  (`state.is_installed`: nicht unter `removed` in `modules.json`). Nur für Aufräumen an
  `pre_delete`/`post_delete`: Dateien oder Zeilen zu einer endgültig gelöschten Zeile löschen — keine
  Funktion, keine Mails, kein Netz, keine Ereignisse. Begründung unter
  [Funktionen als Erweiterungen](../konzept/erweiterungen.md#aufräumen-auch-wenn-sie-aus-ist).
- `core/backend/registry/test_receivers.py` prüft: kein `.connect(` in `apps.py` der Module,
  `cleanup=True` nur an Lösch-Signalen, und das Verhalten bei an, aus und deinstalliert.

## Das Label ist der Vertrag

`modules/scripts/backend/apps.py` setzt `label = "scripts"`,
`core/backend/platform/apps.py` `label = "core"`. Django leitete das Label sonst aus dem
letzten Teil des Paketnamens ab — `backend` und `platform` —, und Tabellennamen,
Migrationen und die Zeile `ModuleSettings(module="scripts")` hingen an einem anderen Namen.
Weil das Label blieb, hat der Umzug nach dem White Paper keine Zeile in der Datenbank
verändert.

## Stand

Teil A des [Plugin-Plans](../roadmap/v1-0/plugins.md) — die Naht ziehen, ohne neues
Verhalten — ist fertig: `core`-App, Registry, API-Umzug, `Table` statt
`isinstance(row, Recording)`, Sicherung je Modul, `UserSettings` aufgespalten,
`types.ts` geteilt, Seitenleiste und SPA, Routen umgedreht.

Teil B ist mit [Core 1.0](../roadmap/v1-0/index.md) gebaut — als **Mittelweg**: ein Paket
enthält den Quelltext eines Moduls und wird mit dem Core zusammen gebaut, statt zur Laufzeit
geladen zu werden. Module lassen sich installieren, deinstallieren und ohne Neustart ein- und
ausschalten; abgeschaltete bleiben in der Registry, die Tür ist
[`module_gate.py`](../../core/backend/platform/module_gate.py). Wie das abläuft, steht unter
[Module verwalten](module-verwalten.md). Offen ist die Signatur der Pakete.
