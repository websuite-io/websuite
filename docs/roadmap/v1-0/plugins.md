# Aus einer Anwendung eine Plattform machen

Umbauplan. Jeder Schritt ist für sich abschliessbar, und nach jedem läuft die App.

**Stand:** Teil A ✅ mit [0.6](../v0-6/index.md). Teil B ✅ mit [1.0](index.md) — aber als
**Mittelweg** (Quelltext im Paket, gemeinsam gebaut) statt mit einem Lader zur Laufzeit; siehe
[Teil B](#teil-b--der-durchstich). Was unten über SDK, Import-Map und die geteilte Laufzeit
steht, ist damit zurückgestellt, nicht widerlegt.

---

## Warum

modulstack.app kann heute eines: Skripte auswendig lernen. Es soll die Grundlage für mehrere
Programme werden — „Skript üben" als ein Modul, daneben ein CRM, ein Ticketsystem und
was noch kommt. Module sollen sich als ZIP installieren lassen, mit eigenem Frontend
**und** eigenem Backend, wie bei WordPress oder Nextcloud.

Das ist nicht hypothetisch. Der [CRM-Plan](../../module/crm/roadmap/funktionsliste.md) ist ein ausgearbeiteter Plan über
640 Zeilen — und er baut das CRM **in die `scripts`-App hinein**: „*Dateien:*
`modules/scripts/backend/models.py`, neue Migration, `modules/scripts/backend/tables.py`". Genau diese
Entscheidung kehrt dieser Plan um.

> Wird das CRM jetzt hineingebaut, muss es später wieder herausgelöst werden. Das
> Ticketsystem wäre die dritte Runde desselben Fehlers. **Der billigste Zeitpunkt für
> die Modulgrenze ist der, bevor das zweite Modul entsteht.**

### Entschieden

| Frage | Entscheidung |
|---|---|
| Wie kommt das Frontend eines Plugins an? | **Vorkompiliert im ZIP**, zur Laufzeit nachgeladen |
| Wer schreibt Plugins? | **Auch Dritte, als Produkt** — versionierte Schnittstelle, Signatur, Berechtigungen |
| Wie navigiert man zwischen Modulen? | **Seitenleiste** (`shadcn-svelte sidebar`) — seit [Core 0.8](../v0-8/index.md#app-menü-statt-seitenleiste) ein **App-Menü** oben links |
| Wie viele Datenbanken? | **Eine.** Trennung über Djangos App-Label |
| Wo lebt die Fachlichkeit von heute? | **„Skript üben" wird das erste Plugin** |

---

## Das Problem, an dem sich alles entscheidet

WordPress und Nextcloud sind PHP. PHP wird zur Laufzeit interpretiert: eine
hochgeladene Datei wirkt beim nächsten Aufruf. Darauf beruht ihr ganzes
Plugin-Modell.

modulstack.app besteht aus zwei Hälften mit **gegensätzlichen Eigenschaften**:

| | Backend (Django) | Frontend (SvelteKit + Tailwind) |
|---|---|---|
| Natur | Laufzeit-Import, wie PHP | **Compiler** |
| Was übersetzt wird | nichts | Svelte zu JavaScript, **und** Tailwind zu CSS |
| Plugin aus Quelltext laden | geht | **geht nicht** |
| Preis | Neustart | Plugin muss **fertig gebaut** ankommen — JS *und* CSS |

Der Neustart ist unvermeidlich: Djangos App-Registry wird bei `django.setup()`
eingefroren. Es gibt kein echtes Hot-Reload, und das zu verstecken wäre eine Lüge an
einer Stelle, an der sie auffällt.

Daraus folgt der ganze Entwurf:

- **Backend:** echte Laufzeit-Plugins. Ein Plugin ist ein Python-Paket, das Django beim
  Start findet. Installation heisst: entpacken, migrieren, neu starten.
- **Frontend:** vorkompilierte ES-Module über eine **geteilte Laufzeit**. Das ist das
  Muster von Grafana, Backstage und VS Code — nicht das von WordPress.

---

## Was uns entgegenkommt

Nachgeprüft, nicht vermutet. Der Bestand ist besser vorbereitet, als er aussieht —
mehrere Gelenke sind schon da und warten nur darauf, benutzt zu werden.

### `Table` ist bereits die Plugin-Schnittstelle

[`backend/scripts/tables.py:30-43`](../../../modules/scripts/backend/tables.py#L30-L43):

```python
@dataclass(frozen=True)
class Table:
    model: type
    columns: tuple                                    # lesen, schreiben, filtern
    readonly: tuple = ("id", "user_id", "created_at")
    fixed: dict = field(default_factory=dict)         # z.B. {"kind": Recording.AUDIO}
    owned_via: str | None = None                      # Besitz über eine Relation
```

Das ist genau die Form, die ein Modul braucht, um dem Frontend Tabellen bekannt zu
machen. `TABLES` ist ein gewöhnliches Dict, das **spät** gelesen wird
(`backend/scripts/api.py:31` — heute [`db_api.py`](../../../core/backend/database/db_api.py) — erst im Request,
[`backup_io.py:514`](../../../modules/scripts/backend/backup_io.py#L514) lazy im Funktionsrumpf) — ein
`register_table()` aus `AppConfig.ready()` würde sofort greifen.

**`owned_via` wird von keinem einzigen Eintrag benutzt.** Ein vorgebautes Gelenk, das
seit dem Serverumzug darauf wartet, dass jemand eine Tabelle registriert, die ihrem
Besitzer nicht direkt gehört.

### `Owned` ist eine fertige Plattform-Garantie

[`models.py:8-46`](../../../modules/scripts/backend/models.py#L8-L46): UUID als Primärschlüssel (der
Browser legt offline an, eine Sicherung bringt ihre eigene mit), Eigentümer,
Entstehungszeit — und `OwnedQuerySet.for_user()`, dessen Docstring es den Ersatz für
45 Row-Level-Security-Regeln der alten Cloud nennt.
[`test_ownership.py`](../../../modules/scripts/backend/test_ownership.py) prüft es **parametrisiert über
jedes Modell mit Eigentümer**. Ein CRM-`Kontakt(Owned)` wäre eine Zeile und bekäme das
geschenkt.

Und: **`Owned` ist abstrakt.** Der Umzug in eine `core`-App kostet deshalb *keine*
Datenmigration. Das ist hier echtes Glück.

### Die Datenschicht ist schon generisch

[`restClient.ts`](../../../core/frontend/api/restClient.ts) bietet `from(table: string)` — kein
Tabellenname ist verdrahtet. Eine CRM-Tabelle käme **ohne eine Zeile Änderung** durch.
Dasselbe gilt für `storage.from(bucket)`.

### Die Design-Tokens tragen über jede Modulgrenze

[`app.css`](../../../core/frontend/design/app.css) benennt Farben **semantisch** (`--success-subtle-foreground`,
nicht `--green-100`), für beide Helligkeiten, und `@theme inline` sorgt dafür, dass
jede Tailwind-Utility auf `var(--…)` zeigt. Ein Plugin, das nur Tokens benutzt, erbt
Design, Helligkeit und Akzentfarbe automatisch — ohne eine Zeile Absprache.

`themeToCss()` in [`designTokens.ts`](../../../core/frontend/design/designTokens.ts) ist obendrein der
Beweis, dass zur Laufzeit eingehängtes CSS hier funktioniert: der Design-Editor macht
seit jeher nichts anderes.

### Domänenfrei und sofort wiederverwendbar

`src/lib/components/ui/**` (114 Dateien), `PageShell`, `confirmDialog`, `Toaster`, der
gesamte Theme-Stack und die Authentifizierung enthalten **kein einziges** fachliches
Wort. Rund 7.800 Zeilen, die jedes Modul erbt.

---

## Was im Weg steht

Ebenfalls nachgeprüft. Sechs Blockaden auf dem Weg „ZIP hochladen → Modul erscheint",
und sie sind voneinander unabhängig.

### 1. Routen sind eine Tabelle aus der Bauzeit

SvelteKit liest `src/routes/` beim Bauen und erzeugt eine feste Node-Tabelle (heute 16
Einträge). Eine Route, die zur Bauzeit nicht existiert, ist nicht erreichbar. Es gibt
**kein** `[...rest]`-Catch-all, das man als Wirt missbrauchen könnte.

### 2. Es gibt keinen einzigen Erweiterungspunkt

Die Hauptnavigation in [`+layout.svelte`](../../../core/frontend/shell/Shell.svelte) ist literales
Markup: drei `goto()`-Aufrufe im Avatar-Menü, zwei davon fachlich („Meine Skripte",
„Fällige Übung"). Die Reiter der Einstellungen sind ein `const TABS` mit typgeprüfter
`TabId` — **zur Bauzeit geschlossen**, der Compiler lässt gar keinen neuen Wert zu.

Das Muster, das gebraucht wird, existiert schon — aber eine Ebene tiefer und nicht
erweiterbar: `ScriptModeSwitcher.svelte` (seit Core 0.8 entfernt)
baut seine Leiste aus einem `$derived`-Array `{label, href, icon, exact, locked}`.
Genau das, nur aus einer Registry gefüllt.

### 3. `.svelte` im ZIP ist kein ausführbarer Code

Svelte-Komponenten müssen übersetzt werden. Also liefert das Plugin fertiges
JavaScript — und dann beginnt das eigentliche Problem:

> **Svelte 5 braucht genau *eine* Instanz von `svelte/internal/client`.** Runes hängen
> an einem gemeinsamen Zustandsgraphen. Zwei Kopien der Laufzeit ergeben keinen Fehler,
> sondern **stillen Zustandsverlust**: Knöpfe tun nichts, Werte aktualisieren sich
> nicht, und nichts in der Konsole sagt warum.

Deshalb ist die geteilte Laufzeit unten keine Optimierung, sondern Pflicht.

### 4. Tailwind erzeugt CSS aus dem Quelltext — die Falle, die man am spätesten bemerkt

`@import 'tailwindcss'` scannt beim Bauen den Quelltext. Eine Klasse, die **nur** in
einem nachgeladenen Plugin vorkommt — `grid-cols-7`, `bg-success-subtle`, `max-w-2xl` —
erzeugt **kein CSS** und tut schlicht nichts.

Nichts bricht. Es sieht nur falsch aus, und niemand weiss warum. Die Antwort steht
unten im Vertrag: **das Plugin bringt sein eigenes fertiges Stylesheet mit.**

### 5. Kein CSP, gleiche Herkunft, volle Rechte

Es gibt keinen `Content-Security-Policy`-Header, kein `kit.csp`, keinen iframe.
[`restClient.ts`](../../../core/frontend/api/restClient.ts) schickt `credentials: 'same-origin'` samt
CSRF-Zeichen. Fremdes JavaScript im selben Ursprung hat damit **vollen Zugriff auf
`/api` mit der Sitzung des Benutzers**. Dazu unten ein eigener Abschnitt.

### 6. Daten und Auslieferung sind nicht vorgesehen

Die Tabellen-Allowlist ist geschlossen; ein Plugin kann nichts speichern, ohne Modell,
Migration und Eintrag. Und `static/` wird zur Bauzeit kopiert, taugt also nicht zum
Ausliefern hochgeladener Dateien.

Für das Zweite gibt es ein Vorbild im Haus:
[`media.py`](../../../modules/scripts/backend/media.py) liefert über `/api/media/file?path=…` schon
heute benutzergebundene Dateien aus. Dieselbe Mechanik trägt `/api/plugins/<id>/<datei>`.

### Und sieben Stellen im Bestand

| # | Stelle | Was daran klemmt |
|---|---|---|
| 1 | `modules/scripts/backend/` ist die **einzige** Django-App | Auth, Konto, Design, Dateien und Sicherung liegen in der Fach-App. Ein CRM hätte keinen Ort. |
| 2 | [`urls.py:11`](../../../core/backend/config/urls.py#L11) | `from scripts.api import api` — das Projekt importiert seine API aus der Fachlichkeit |
| 3 | [`tables.py`](../../../modules/scripts/backend/tables.py) | flache Whitelist, 10 von 11 Einträgen fachlich |
| 4 | `backend/scripts/api.py` (heute [`db_api.py`](../../../core/backend/database/db_api.py)) | der „generische" Layer kennt `Recording` an vier Stellen |
| 5 | [`backup_io.py`](../../../modules/scripts/backend/backup_io.py) | `EXPORT_TABLES` als Literal + **330 Zeilen** handgeschriebenes `restore()`. Wächst linear mit jedem Modul. **Teuerster Posten.** |
| 6 | `src/lib/types.ts` (heute [`platform/types.ts`](../../../core/frontend/platform/types.ts) und [`modules/scripts/frontend/types.ts`](../../../modules/scripts/frontend/types.ts)) | 320 Zeilen, `Brightness` neben `ScriptSection`; 33 Dateien hängen daran |
| 7 | `/dashboard` **ist** die Skriptliste | während [`modules/scripts/frontend/pages/ScriptsPage.svelte`](../../../modules/scripts/frontend/pages/ScriptsPage.svelte) ein 8-Zeilen-Redirect dorthin ist — genau verkehrt herum |

Dazu trägt `UserSettings` sechs **fachliche** Spalten (vier Punktabzüge,
`speech_engine`, `whisper_model`) in der geteilten Konto-Zeile, und die ganze Kette
darüber ist darauf verdrahtet.

Grob **64 % Fachlichkeit zu 36 % Plattform** nach Zeilen.

> Dieser Abschnitt ist die **Ausmessung vom Anfang** und bleibt im Präsens stehen,
> damit nachlesbar bleibt, warum die Reihenfolge weiter unten so aussieht, wie sie
> aussieht. Was davon schon erledigt ist, sagen die Haken unter „Reihenfolge".

---

## Core und Modul

> **Im Core steht, was jedes Modul braucht und kein Modul anders haben darf.
> Alles andere ist ein Modul.**

| | Core (`core`) | Modul (Plugin) |
|---|---|---|
| Benutzer, Anmeldung, Sitzung | ✓ | — |
| Design, Helligkeit, Akzent | ✓ | benutzt es |
| Datenschicht `/api/db` | ✓ | registriert Tabellen |
| Dateiablage, Upload | ✓ | benutzt es |
| Sicherung (Rahmen) | ✓ | liefert seinen Teil zu |
| Seitenleiste, Einstellungsseite | ✓ | trägt Einträge bei |
| UI-Komponenten, `PageShell` | ✓ | importiert sie |
| Fachliche Modelle und Seiten | — | ✓ |
| Deinstallierbar | nein | ja |

---

## Das Manifest

Jedes ZIP trägt ein `manifest.json` an der Wurzel. Es ist der einzige Ort, an dem der
Core erfährt, was er vor sich hat.

```jsonc
{
  "id": "crm",                        // [a-z0-9-], zugleich Django-app_label und URL-Teil
  "name": "CRM",
  "version": "1.2.0",
  "description": "Organisationen, Kontakte, Leads.",
  "author": "BIT-TAG",
  "license": "MIT",

  // Gegen welchen Vertrag gebaut wurde. Der Core lehnt ab, was er nicht kennt.
  "apiVersion": "1",

  // Exakt, nicht als Bereich: siehe Blockade 3. Ein Plugin, das gegen eine
  // andere Svelte-Fassung gebaut wurde, scheitert still statt laut.
  "svelte": "5.46.1",

  "backend": { "package": "backend", "app_label": "crm" },
  "frontend": { "entry": "frontend/plugin.js", "css": "frontend/plugin.css" },

  "nav": [
    { "label": "CRM", "icon": "Users", "path": "", "order": 20 }
  ],

  // Was das Plugin anfasst. Wird vor der Installation angezeigt.
  "permissions": ["db", "media", "network"]
}
```

**`id` ist überall derselbe Name** — Verzeichnis, Django-App-Label, Tabellenpräfix
(`crm_kontakt`), URL (`/m/crm`), API-Pfad (`/api/p/crm/`). Ein Name, eine Bedeutung;
das erspart eine Zuordnungstabelle und macht Kollisionen unmöglich statt unwahrscheinlich.

Und weil sie überall derselbe Name ist, darf es für sie nur **eine** Quelle geben.
Die Türschwelle ist [`core/backend/installer/manifest.py`](../../../core/backend/installer/manifest.py): `ID_PATTERN` prüft
die Form, `RESERVED_IDS` schlägt zurück, was die Plattform selbst belegt — und darin
stehen ausdrücklich die `app_label` der eingebauten Apps, denn eine doppelte Kennung
ist dort kein verdeckter Pfad, sondern ein Server, der beim nächsten Start nicht mehr
hochkommt.

Danach ist die Kennung **der Ordnername**: der Installierer (Schritt 13) legt das Paket
unter genau dieser geprüften Kennung ab, statt den Ordner später mit dem JSON zu
vergleichen. Ein Vergleich wäre die zweite Wahrheit, die wir vermeiden wollen — es gibt
nichts zu vergleichen, wenn der Ordner aus dem geprüften Wert *entsteht*. Das Frontend
nimmt die Kennung deshalb als Parameter und prüft sie nicht erneut; was `fromManifest`
aus dem JSON liest, ist nur noch Beschriftung, Symbol und Reihenfolge.

### Wie `nav` zur Seitenleiste wird

Die Regel in einem Satz: **der Eintrag mit leerem `path` ist das Modul selbst, alle
anderen sind seine Untereinträge.** Nennt das Manifest keinen leeren Pfad, steht der
`name` oben und die ganze Liste hängt darunter — `/m/<id>` bedient der Lader ohnehin,
also muss das Modul auch dann erreichbar sein, wenn sein Manifest diesen Pfad nicht
aufführt. Die Reihenfolge eines Moduls in der Leiste ist das kleinste `order` seines
`nav`: ein Modul steht so weit oben wie sein vorderster Eintrag.

`icon` ist ein **Name und keine Komponente**. Ein Manifest ist JSON und kann keine
Svelte-Komponente mitschicken — und die Leiste braucht das Symbol, *bevor* das Bündel
geladen ist. Erlaubt ist eine veröffentlichte Auswahl von Lucide-Namen
([`ICON_NAMES`](../../../core/frontend/shell/registry.ts)); was nicht darauf steht, wird ein
neutrales Kästchen. **Weich mit Absicht**, im Unterschied zu `id`, `version` und
`svelte`, die hart abgewiesen werden: ein Tippfehler in einer Dekoration darf kein
Paket an der Installation hindern.

---

## Der Aufbau eines Plugins

```
crm.zip
├── manifest.json
├── backend/                  # ein Python-Paket
│   ├── __init__.py
│   ├── apps.py               # AppConfig.ready() registriert alles
│   ├── models.py             # erbt von core.models.Owned
│   ├── tables.py             # die Tabellen fürs Frontend
│   ├── api.py                # eigene Endpunkte (optional)
│   ├── backup.py             # Beitrag zu Export/Import
│   └── migrations/
└── frontend/
    ├── plugin.js             # fertig gebautes ESM
    └── plugin.css            # fertig gebautes CSS  ← siehe Blockade 4
```

### Backend: registrieren statt verdrahten

Der Haken existiert schon und ist heute leer — [`apps.py`](../../../modules/scripts/backend/apps.py) ist
der unveränderte `startproject`-Stub:

```python
class CrmConfig(AppConfig):
    name, label = "plugins.crm.backend", "crm"

    def ready(self):
        from core.registry import register_table, register_router, register_backup
        from .tables import TABLES
        from .api import router

        for name, table in TABLES.items():
            register_table(name, table)      # ersetzt das flache Dict
        register_router("/p/crm", router)    # eigene Endpunkte
        register_backup(CrmBackup())         # Export/Import-Beitrag
```

### Frontend: ein Vertrag, kein Framework

```js
import { page, db, ui } from '@modulstack/sdk';
import Kontakte from './Kontakte.svelte';
import Lead from './Lead.svelte';

export default {
  id: 'crm',
  routes: {
    '':          Kontakte,     // /m/crm
    'lead/:id':  Lead          // /m/crm/lead/abc
  },
  settings: [ /* Abschnitte für die Einstellungsseite */ ]
};
```

---

## Das SDK — die einzige erlaubte Abhängigkeit

`@modulstack/sdk` ist der Vertrag. Was dort nicht steht, darf ein Plugin nicht benutzen;
alles andere wäre eine Kopplung, die beim nächsten Umbau bricht.

| Export | Was es ist |
|---|---|
| `db` | die Datenschicht — `db.from('crm_kontakte').select()…` |
| `ui` | die shadcn-Komponenten: Button, Card, Field, Select, Tabs, Dialog … |
| `PageShell` | der Seitenrahmen samt Breiten-Prop |
| `confirmAction` | die Frage „wirklich?" |
| `toast` | Rückmeldung für das, was ausser Sicht fertig wird |
| `currentUser` | wer angemeldet ist |
| `registerSettings` | Abschnitte zur Einstellungsseite beitragen |
| `navigate`, `params` | der winzige Router innerhalb des Moduls |

**Die CSS-Regel** gehört zum Vertrag und ist der Teil, den man sonst zu spät merkt:

> Ein Plugin lässt Tailwind in **seinem eigenen** Build laufen und legt
> `plugin.css` ins ZIP. Der Core hängt sie beim Laden ein und entfernt sie
> beim Entladen. Farben, Radius, Dichte und Schrift erbt es über die Tokens
> (`var(--primary)`, `var(--radius)`) automatisch — **ohne** dafür Tailwind
> zu brauchen.

---

## Wie die geteilte Laufzeit funktioniert

Der Core stellt Svelte und das SDK unter festen Adressen bereit, `app.html` bekommt
eine Import-Map:

```html
<script type="importmap">
{ "imports": {
    "svelte":                  "/_app/runtime/svelte.js",
    "svelte/internal/client":  "/_app/runtime/svelte-internal.js",
    "@modulstack/sdk":           "/_app/runtime/sdk.js"
}}
</script>
```

Das Plugin wird mit genau diesen Namen als `external` gebaut. Dadurch ist sein Bündel
klein (kein eigenes Svelte) **und** es teilt Zustandsgraph, Kontext und Stores mit dem
Core — ohne das wirken `getContext`, Theme und Toasts nicht über die Grenze.

**Eine Sammelroute** trägt alle Module:

```
src/routes/m/[plugin]/[...rest]/+page.svelte
```

Sie lädt das Bündel und übergibt den Restpfad; die Unter-Navigation macht das Plugin
selbst. Ein Fehler beim Laden wird gefangen und angezeigt — **ein kaputtes Plugin darf
die Anwendung nicht mitnehmen.**

### Nebenbei: SvelteKit wird zur SPA

`export const ssr = false` im Wurzel-Layout, `adapter-static` mit
`fallback: 'index.html'`. Drei Gründe fallen zusammen:

1. Zur Laufzeit geladene Module kann der Server nicht vorrendern.
2. Die App **verhält sich längst** als SPA: jede Seite lädt in `onMount` hinter
   `requireUser()`, der SSR-Durchgang liefert nur einen Ladering.
3. `adapter-auto` hat heute gar kein erkanntes Ziel und erzeugt kein `build/` — die
   Auslieferung ist ohnehin ungeklärt und muss für Plugins beantwortet werden.

---

## Die Datenbank

**Eine Datenbank. Keine zweite.**

Django trennt bereits über das App-Label: `scripts_script`, `crm_kontakt`,
`tickets_ticket`. Namenskollisionen sind damit **ausgeschlossen**, nicht nur
unwahrscheinlich — ohne eine Zeile eigenen Code.

Was gegen getrennte Datenbanken spricht:

- Eine Sicherung statt *n*. Der Export, der gerade erst gebaut wurde, müsste sonst
  mehrere Quellen zusammenfügen.
- Eine Transaktion. Ein Import über Modulgrenzen wäre sonst nicht mehr atomar.
- **Modulübergreifende Abfragen blieben möglich.** Die Chronik aus dem [CRM-Plan](../../module/crm/roadmap/funktionsliste.md) will
  Anrufe, Leads *und* das verwendete Skript in einer Zeitleiste zeigen. Mit zwei
  Datenbanken ginge das nicht mehr mit einer Abfrage.
- `DATABASE_ROUTERS` wäre dauerhafte Komplexität für einen Gewinn, den niemand benannt hat.

### Die Verweisregel

| Verweis | Erlaubt? |
|---|---|
| Modul → Core (`Owned`, Benutzer, Datei) | **ja** |
| Modul → eigenes Modell | **ja** |
| Modul → anderes Modul (Fremdschlüssel) | **nein** |
| Modul → anderes Modul (`plugin_id` + `object_id`, lose) | ja |

Der Grund für das Verbot: Mit einem Fremdschlüssel von `tickets` nach `crm` ist nicht
mehr definiert, was beim Deinstallieren von `crm` passiert. Die lose Form kann
baumeln, und das ist ehrlicher als eine Löschkaskade, die man nicht kommen sieht.

---

## Was bei der Installation passiert

```
1. Administrator lädt crm.zip hoch
2. Prüfen, bevor irgendetwas auf die Platte kommt:
     · manifest.json vorhanden und gültig
     · apiVersion bekannt?         sonst Ablehnung mit Begründung
     · svelte-Version passend?     sonst Ablehnung (Blockade 3!)
     · id noch frei?
     · kein Pfad-Ausbruch im Archiv („../..")
     · Prüfsumme / Signatur
3. Entpacken nach plugins/<id>/
4. Zeile in core_plugin anlegen (installiert, noch nicht aktiv)
5. migrate <app_label>
6. Neustart anfordern  ← unvermeidlich, siehe oben
7. Nach dem Neustart: aktivieren
8. Frontend holt /api/plugins, Seitenleiste zeigt den Eintrag
```

**Deaktivieren** nimmt das Modul aus Navigation und Registry; die Daten bleiben.
**Deinstallieren** fragt getrennt nach, ob die Tabellen fallen sollen — mit demselben
getippten Benutzernamen, den der destruktive Import schon verlangt
([`ReplaceDataDialog`](../../../core/frontend/platform/ReplaceDataDialog.svelte)).

---

## Sicherheit — die Grenze ehrlich ziehen

Zwei Dinge müssen offen dastehen, weil sie sich **nicht** wegbauen lassen:

1. **Ein ZIP mit Python auszuführen heisst, dem Autor den Server anzuvertrauen.** Der
   Code läuft mit den Rechten des Serverprozesses. Python lässt sich nicht sinnvoll
   sandboxen.
2. **Fremdes JavaScript im selben Ursprung hat vollen Zugriff auf `/api`** mit der
   Sitzung des Benutzers — einschliesslich CSRF-Zeichen, Sitzungskeks und localStorage.

Das ist bei WordPress nicht anders, und WordPress ist trotzdem ein Produkt. Aber es ist
eine **Vertrauensentscheidung**, keine technische Absicherung, und die Oberfläche muss
das sagen, statt Sicherheit zu suggerieren.

Was daraus folgt:

- Nur Administratoren dürfen installieren.
- Pakete werden signiert; die Prüfsumme steht im Verzeichnis.
- Das Manifest nennt Berechtigungen, und sie werden **vor** der Installation angezeigt.
- Ein Satz im Dialog: „Dieses Modul führt eigenen Code auf dem Server aus. Installiere
  nur, was du oder jemand, dem du vertraust, geschrieben hat."

Eine echte Trennung ginge nur über iframes mit `postMessage` — und kostete das
gemeinsame Layout, die `ui/**`-Komponenten und jede Integrationstiefe. Für eine
Plattform, deren Module wie ein Programm wirken sollen, ist das der falsche Tausch.
Das ist eine bewusste Entscheidung, keine Nachlässigkeit.

---

## Verträglichkeit über die Zeit

`apiVersion` ist eine ganze Zahl und zählt nur hoch, wenn der Vertrag **bricht**. Neue
Exporte im SDK brechen nichts.

Die unangenehme Kopplung ist Svelte. Ein gegen 5.46 gebautes Plugin kann an 5.60
brechen — und zwar **still** (Blockade 3). Deshalb:

- die exakte Version steht im Manifest
- der Core vergleicht beim Laden und **verweigert** bei Abweichung, mit einer Meldung,
  die sagt was zu tun ist — besser als ein weisser Schirm
- ein Svelte-Update im Core ist damit ein Ereignis, das alle Plugins neu gebaut haben
  wollen. Das ist der Preis dieser Bauform, und er gehört ins Entwicklerhandbuch.

---

## Reihenfolge

Nach jedem Schritt läuft die App, und alle Prüfungen sind grün.

### Teil A — die Naht ziehen (kein neues Verhalten)

- [x] **1 — `core`-App.** `Owned`/`OwnedQuerySet` dorthin. Weil `Owned` **abstrakt**
      ist, kostet das keine Datenmigration. `SectionOwnedQuerySet` löschen (toter Code).
- [x] **2 — Die Registry.** `core/backend/registry/__init__.py` mit `register_table/router/backup`.
      `tables.py` ruft sie, statt ein Dict zu exportieren. `owned_via` endlich benutzen.
- [x] **3 — Die API-Instanz umziehen.** `NinjaAPI` nach `core/backend/platform/api.py`, dazu Auth, Konto,
      Medien und den Sicherungs-Rahmen. `urls.py` entkoppeln. Reines Verschieben — die
      `# noqa: E402 (circular otherwise)`-Notlösungen in `api.py` fallen dabei von
      selbst weg.
- [x] **4 — `api.py` von `Recording` befreien.** Die vier Sonderfälle als Felder der
      `Table`-Dataclass ausdrücken. Erst danach ist `/db` wirklich modulneutral.
- [x] **5 — `backup_io.restore()` pro Modul delegieren.** 330 Zeilen mit fachlicher
      Reihenfolgenlogik. **Der teuerste Posten, deshalb allein.**
- [x] **6 — `UserSettings` aufspalten.** Plattform-Spalten bleiben, fachliche gehen in
      ein `module_settings`-JSON je Modul. `settingsDraft.ts` füllt seine Reiter aus
      Modulbeiträgen statt aus Literalen.
- [x] **7 — `types.ts` teilen.** 33 einzeilige Importwechsel, vom Typprüfer bewacht.
- [x] **8 — Seitenleiste und SPA.** `shadcn-svelte add sidebar` (gab es noch nicht),
      `ssr = false`, `adapter-static`.
- [x] **9 — Routen umdrehen.** `/dashboard` wird Modulübersicht, die Skriptliste zieht
      nach `/scripts`, „Fällige Übung" nach `/scripts/practice`. Navigation aus der
      Registry ([`registry.ts`](../../../core/frontend/shell/registry.ts) rechnet,
      [`registry.svelte.ts`](../../../core/frontend/shell/registry.svelte.ts) hält,
      `AppSidebar.svelte` zeichnete — seit [Core 0.8](../v0-8/index.md#app-menü-statt-seitenleiste) [`AppLauncher.svelte`](../../../core/frontend/shell/AppLauncher.svelte)).

      > **Abweichung vom ersten Entwurf:** hier stand `/m/scripts`. Die Skriptliste
      > bleibt unter `/scripts`, auch nachdem sie in Schritt 11 ein Plugin wird.
      > `/m` soll **genau eines** bedeuten — „hier bedient ein zur Laufzeit geladenes
      > Bündel" —, und das ist eine Aussage über die Auslieferung, nicht über den Rang
      > eines Moduls. Das `href`-Feld des Registry-Eintrags ist genau das Gelenk, das
      > eingebaute und geladene Module für die Navigation gleich aussehen lässt; wer
      > eingebaute Module nach `/m` zwingt, wirft dieses Gelenk weg und bekommt dafür
      > nur eine Umleitung mehr.

### Teil B — der Durchstich

!!! note "Gebaut als Mittelweg (Core 1.0, 17. Oktober 2026)"

    Teil B ist **anders gebaut als hier geplant**. Statt fertig gebautem JavaScript, das zur
    Laufzeit nachgeladen wird, enthält ein Paket den **Quelltext** eines Moduls; der Server
    baut ihn mit dem Core zusammen und startet neu. Damit entfallen SDK, Import-Map, die
    geteilte Svelte-Laufzeit (Blockade 3), das eigene Stylesheet (Blockade 4) und die
    Sammelroute `/m/<id>` (Blockade 1) — die Routen bringt das Modul in
    `modules/<name>/routes/` mit. Der Preis: Installieren braucht einen Neubau des Frontends
    (rund 20 Sekunden) und einen Neustart. Den bräuchte der Lader auch, denn Python-Code kommt
    ohnehin nur mit einem Neustart in Django.

    Was daraus geworden ist, steht unter [Version 1.0](index.md) und
    [Module verwalten](../../backend/module-verwalten.md). Der Lader zur Laufzeit bleibt
    möglich (`fromManifest` in `registry.ts` ist dafür noch da), aber erst, wenn Pakete von
    Dritten kommen sollen, die der Betreiber nicht selbst baut.

- [x] **10 — ~~SDK und Lader~~ Gemeinsam bauen.** Routen im Modul, gespiegelt nach
      `src/routes/(module)/`; das Frontend wird mit dem Core gebaut.
- [x] **11 — „Skript üben" wird ein Paket.** `app_label` bleibt `scripts`, also **keine
      Datenmigration** — [Skript 0.8.1](../../module/skript/roadmap/v0-8-1/index.md). Die
      Megabytes wandern nicht: ONNX-WASM gehörte schon zum Modul, Monaco gehört zum Core
      (Design-Editor).
- [x] **12 — Ein zweites Minimalmodul.** `hello`: ein Modell, eine Migration, eine Seite —
      als ZIP installiert und wieder deinstalliert, ohne dass der Core angefasst wurde.
- [x] **13 — Die Installationsoberfläche.** Bereich **Module** in den Einstellungen; der
      Zielordner entsteht aus dem geprüften Namen, nie aus einem Pfad im Archiv.
- [ ] **14 — Verträglichkeit und Signatur.** Verträglichkeit ✅ (`requires_core`,
      `depends_on`, `npm_dependencies`, Berechtigungen). **Signatur offen** — sie setzt voraus,
      dass jemand signiert (Offene Frage 3).

---

## Verhältnis zum CRM-Plan

Der [CRM-Plan](../../module/crm/roadmap/funktionsliste.md) bleibt gültig in allem, was er **fachlich** sagt: die Zielstruktur
(Organisation, Kontakt, Lead, Aktivität), die Chronik, der NocoDB-Abgleich, die
ID-Regeln, die festgelegten shadcn-Komponenten, SalesSuite als Vorbild.

Was sich ändert, ist **wo** es gebaut wird. Statt `modules/scripts/backend/models.py` und
`modules/scripts/backend/tables.py` entsteht `plugins/crm/`. Die Aufwandsschätzungen bleiben
weitgehend gültig — die Modulgrenze kostet einmalig, nicht pro Funktion.

!!! note "Seit 0.7: `modules/crm/`"

    Mit der [Ordnerstruktur nach dem White Paper](../v0-7/index.md#ordnerstruktur-nach-dem-white-paper)
    gibt es den Ort schon: ein eingebautes Modul liegt unter `modules/<name>/` mit `module.json`,
    `backend/` und `frontend/` und wird über `products/<name>/product.json` eingeschaltet. Das CRM
    entsteht also unter `modules/crm/` — ob es danach als Plugin ausgeliefert wird, ist eine Frage
    der Auslieferung, nicht des Ordners.

**Empfehlung: das CRM wird das erste echte Plugin**, gebaut nach Teil B. Es ist die
ehrlichste Prüfung des Vertrags, die es gibt: wenn das CRM ohne Core-Änderung entsteht,
trägt die Architektur; wenn nicht, zeigt sich das an einem Modul, das ohnehin gebaut
werden soll.

Zwei Punkte aus dem [CRM-Plan](../../module/crm/roadmap/funktionsliste.md), die dann zum **Core** gehören statt ins CRM:
„Hauptnavigation" (Punkt 1) wird die Seitenleiste, und „Produktionseinstellungen"
(Punkt 8) fällt mit der SPA-Umstellung zusammen.

---

## Risiken und Handprüfung

1. **Svelte koppelt Core und Plugin — und scheitert still.** Die wahrscheinlichste
   Quelle schwer auffindbarer Fehler. Prüfen: ein Plugin mit absichtlich falscher
   `svelte`-Angabe hochladen; es muss mit klarer Meldung abgelehnt werden, nicht
   halb laufen.
2. **Tailwind-Klassen des Plugins.** Prüfen: ein Plugin benutzt `grid-cols-7`. Ohne
   eigenes `plugin.css` muss das Layout sichtbar falsch sein — und mit funktionieren.
   Wer das nicht einmal gesehen hat, sucht später stundenlang.
3. **Die Design-Probe.** Akzentfarbe in den Einstellungen wechseln — das Plugin **muss**
   mitgehen. Das beweist, dass die Tokens über die Grenze wirken.
4. **`backup_io.restore()`.** 330 Zeilen mit Vorwärtsverweisen und begründeter
   Löschreihenfolge. Prüfen: Rundlauf mit **zwei** Modulen, exportieren, löschen,
   importieren, zählen.
5. **`SeparateDatabaseAndState`** ist die einzige Stelle im Plan, an der Daten verloren
   gehen können. Vorher sichern — es liegt nicht ohne Grund schon ein
   `db.sqlite3.vor-migration-*` auf der Platte.
6. **Ein kaputtes Plugin.** Prüfen: Bündel mit Syntaxfehler hochladen. Die App muss
   stehen bleiben und den Fehler nennen.
7. **Pfad-Ausbruch im Archiv.** Prüfen: ZIP mit `../../etc/passwd` als Eintrag. Muss
   abgelehnt werden, bevor etwas auf die Platte kommt.
8. **Neustart.** Der Ablauf muss offen sagen, dass einer nötig ist, und wann er
   erledigt ist.
9. **Deinstallieren.** Prüfen: Modul mit Daten entfernen, Rückfrage, danach darf kein
   verwaister Fremdschlüssel bleiben.
10. **SPA-Umstellung** ändert die Auslieferung — Caddy braucht `index.html` als
    Fallback. Betrifft die Produktion, nicht `dev.sh`.

---

## Verifikation

```
npm run check          # 0 Fehler, 0 Warnungen
npm run test
npm run build
npm run audit:palette
cd backend && .venv/bin/python -m pytest
```

**Neue Tests:**

- Registry — zwei Module registrieren Tabellen, ohne zu kollidieren; ein doppelter Name
  wird abgelehnt
- Manifest — Pfad-Ausbruch im ZIP, unbekannte `apiVersion`, falsche Svelte-Version,
  belegte `id`
- Ownership — weiterhin parametrisiert über **jedes** Modell, auch die der Module
- Sicherung — Rundlauf mit zwei Modulen
- Plugin-Lader — defektes Bündel nimmt die App nicht mit

---

## Offene Fragen

1. **Dürfen Plugins eigene Python-Abhängigkeiten mitbringen?** Wenn ja: ein venv je
   Plugin oder ein gemeinsames? Beides hat unangenehme Seiten — ein gemeinsames führt
   zu Versionskonflikten, je eines zu einem Vielfachen an Plattenplatz und einer
   Ladereihenfolge, die Django so nicht vorsieht. Bis das entschieden ist: Plugins
   dürfen nur benutzen, was der Core schon hat.
2. **Mehrbenutzerbetrieb.** Heute gibt es ein Konto. „Berechtigungen je Plugin" setzt
   eine Rollenverwaltung voraus, die es nicht gibt. Solange es bei einem Konto bleibt,
   ist „nur Administratoren dürfen installieren" dasselbe wie „der Benutzer darf es".
3. **Ein Verzeichnis für Plugins?** Signatur und Prüfsumme setzen voraus, dass jemand
   signiert. Das ist ein eigenes Vorhaben neben der Software.
