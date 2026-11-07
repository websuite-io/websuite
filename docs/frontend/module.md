# Module anmelden

Die eine Regel, aus der sich der Rest ergibt: **die Plattform kennt ihre Module
nicht, die Module melden sich bei ihr.** Wie das hinten aussieht, steht unter
[Registry und Modulgrenze](../backend/registry.md).

Vorne meldet sich ein Modul so an:
[`modules/scripts/frontend/module.ts`](../../modules/scripts/frontend/module.ts) ruft in
seinem `register()` `modules.register({ id, label, icon, href, order, children, settings,
backupLabels, kind, slots, widgets, windows, storeSources, appStore, public, messages, setupSteps })`;
[`AppLauncher.svelte`](../../core/frontend/shell/AppLauncher.svelte) (der App-Umschalter
oben links, gleich nach dem Logo), die Kopfzeile in [`Shell.svelte`](../../core/frontend/shell/Shell.svelte) und [`/dashboard`](../../core/frontend/shell/DashboardPage.svelte)
lesen nur diese Felder und kennen kein Modul. Vorher war das literales Markup im Wurzel-Layout — drei `goto()`
in einem Avatar-Menü, zwei davon fachlich.

**Wer `register()` ruft, entscheidet das Produkt.** [`src/modules.ts`](../../src/modules.ts)
liest `products/<name>/product.json` und findet die `module.ts` jedes genannten Moduls über
ihren Ordner (`import.meta.glob`). Die Hülle (`core/frontend/shell/Shell.svelte`) bekommt
diese Funktion vom Wurzel-Layout übergeben und ruft sie einmal, vor dem ersten Zeichnen —
importieren dürfte sie sie nicht, denn der Core kennt kein Modul.

Zwei Felder bringen mit, was die Plattform vorher selbst über „Skript üben" wusste:

- **`settings`** — der eigene Reiter auf der Einstellungsseite: eine Beschreibung der Felder
  (Vorgaben, Normalisierung, Abschnitte) und die Komponente, die sie zeichnet. Siehe
  [Design und Einstellungen](design.md#einstellungen-entwurf-gegen-gespeichert).
- **`backupLabels`** — wie die Tabellen des Moduls in der Sicherung heissen.

**Seiten einer App.** Reiter in der Kopfzeile gibt es nicht. Hat eine App mehrere Seiten,
legt sie ein `+layout.svelte` in ihre Routen und zeichnet darin
[`AppSidebarLayout`](../../core/frontend/shell/AppSidebarLayout.svelte), aufgebaut wie die
Einstellungen: links Titel und Seitenleiste mit Symbolen (`SideItem`, optional in Gruppen
mit Zwischenüberschrift, `external` für Links hinaus, `count` für eine Zahl), rechts der
Inhalt; am Handy eine Reihe zum Wischen. Seiten darin behalten ihr `PageShell`, den Rand
liefert das Layout. `children` in `register()` bleiben Schnelllinks auf den Karten der
Übersicht.

**Der App-Umschalter** sieht aus wie in Nextcloud: ein Knopf mit Raster. Daneben steht, was offen
ist: der **Reiter der App**, in der man ist (`CurrentAppTab.svelte`; am Handy nur das Symbol), dahinter
die **Fenster** des Desktops (Steckplatz `header-start`). Liegen Fenster über der Seite, holt ein Klick
auf den Reiter die Seite nach vorn (seit 22.10.2026). Der Umschalter öffnet eine Fläche mit jeder App als rundem Symbol, zuerst die
Übersicht, darunter die Einstellungen. Eine App mit **`appStore: true`** (der
[Store](../module/store/index.md)) steht nicht zwischen den anderen, sondern als „+“ am Ende.

**`href` ist das Gelenk.** Ein eingebautes Modul steht unter seinem eigenen Pfad
(`/scripts`), ein geladenes unter `/m/<id>` — und das App-Menü sieht den
Unterschied nicht. Deshalb zieht „Skript üben" auch dann nicht nach `/m/scripts`,
wenn es ein Plugin wird: `/m` soll genau eines bedeuten, nämlich „hier bedient ein
zur Laufzeit geladenes Bündel". Das ist eine Aussage über die Auslieferung, nicht
über den Rang eines Moduls.

**`setupSteps`** sind Schritte in der Einrichtung (`/einrichtung`). Sie stehen nach der Lizenz
und vor „fertig": `{ id: '<modul>.…', title: '<Textschlüssel>', order?, load }`. Die
Komponente bekommt `next()` und `back()`. Beispiel: libreworkspace, mit oder ohne
(`modules/libreworkspace/frontend/setup/LibreWorkspaceStep.svelte`).

**`messages`** sind die Texte des Moduls je Sprache, für `t()`, nur unter der eigenen
Kennung. Siehe [Sprachen](sprachen.md#texte-eines-moduls).

## Seiten ohne Anmeldung

**`public`** nennt Seiten des Moduls, die ohne Anmeldung gehen, etwa die Einrichtung:
`public: ['/libreworkspace/einrichtung']`. Darunter liegende Seiten gehören dazu. Erlaubt
sind nur Adressen unter dem eigenen `href`, sonst wirft `register()` einen Fehler. Die Hülle
zeichnet solche Seiten für Abgemeldete mit einem schlichten Rahmen: Logo, Helligkeit und
Lizenzhinweis, aber kein App-Knopf und kein Konto. Angemeldete sehen sie auch dann, wenn ihre
Gruppe die App nicht hat.

Die Seite ruft dann kein `requireUser()`. **Geschützt wird am Server**: Die Endpunkte meldet
das Modul mit `register_router(..., public=True)` an, siehe
[Seiten ohne Anmeldung](../backend/registry.md#seiten-ohne-anmeldung). `public` vorne
entscheidet nur über den Rahmen.

## Warum Plugins vorne fertig gebaut ankommen müssen

Die beiden Hälften haben gegensätzliche Eigenschaften:

| | Backend (Django) | Frontend (SvelteKit + Tailwind) |
|---|---|---|
| Natur | Laufzeit-Import, wie PHP | **Compiler** |
| Was übersetzt wird | nichts | Svelte zu JavaScript, **und** Tailwind zu CSS |
| Plugin aus Quelltext laden | geht | geht nicht |
| Preis | Neustart | Plugin muss fertig gebaut ankommen — JS *und* CSS |

Daraus folgt der Entwurf: hinten echte Laufzeit-Plugins (entpacken, migrieren, neu
starten — Djangos App-Registry friert bei `django.setup()` ein, es gibt kein echtes
Hot-Reload), vorne vorkompilierte ES-Module über eine geteilte Laufzeit. Das ist das
Muster von Grafana, Backstage und VS Code, nicht das von WordPress.

## Widgets

Seit [Core 1.0.1](../roadmap/v1-0-1/index.md). Ein Modul meldet Widgets an seinem Eintrag an,
wie seine Einstellungen; ein Dashboard zeigt sie, ohne das Modul zu kennen, und das Modul
hängt nicht vom Dashboard ab. Der Vertrag steht in
[`widgets.ts`](../../core/frontend/shell/widgets.ts):

```ts
modules.register({
  id: 'crm',
  // …
  widgets: [
    {
      type: 'crm.leads',                    // <modul>.<name>, eindeutig
      title: 'Leads',
      description: 'Offene Leads im Verkaufsprozess und Kunden',
      icon: 'Building2',
      category: 'kpi',                       // apps, kpi, monitoring, chart, info, action
      sizes: ['s', 'm'],                     // die erste ist die Vorgabe
      load: () => import('./widgets/LeadsWidget.svelte'),
      multiple: false
    }
  ]
});
```

Weitere Felder: `label(config)` (Titel aus den Einstellungen), `config` (Felder für den
Einstellungsdialog: `text`, `number`, `boolean`, `select` — dessen `options` auch zur Laufzeit
gebildet), `defaults`, `minSize`/`maxSize`, `requires: 'staff'`, `sample: true` für
Beispieldaten (der Rahmen schreibt das sichtbar dazu), `frame: 'bare'` für Kacheln ohne
Kopfzeile und `variants()` für fertig eingestellte Einträge im Katalog — so steht dort jede
App einzeln („App: CRM“) statt eines Widgets „App“, bei dem man erst wählen muss.

**Große Ansicht** (seit Core 1.3.2): `detail: () => import('./widgets/LeadsDetail.svelte')`. Dann
zeigt der Rahmen in der Kopfzeile „Vergrößern“, und ein Klick öffnet die Komponente in einem
Dialog – mit denselben Einstellungen (`config`) und `close()`. Erst geladen, wenn sie aufgeht.
Beispiel: das Widget „Leads“ des CRM zeigt klein die offenen Leads, groß alle Phasen mit ihrer
Zahl. Ohne `detail` bleibt alles wie bisher; Kacheln ohne Kopfzeile (`frame: 'bare'`) haben keine.

**Ein Widget umziehen.** Der Typ steht in jeder gespeicherten Anordnung; umbenennt oder
entfernt ein Modul ein Widget, meldet es den Umzug neben `widgets` an — das Dashboard tauscht
ihn beim Laden aus, statt „nicht verfügbar“ zu zeigen. Melden darf ihn nur das Modul, dem der
alte Typ gehört; der neue darf einem anderen gehören:

```ts
widgetMoves: [
  { from: 'libreworkspace.app', to: 'dashboard.app', config: (old) => ({ app: `libreworkspace.${old.app}` }) }
]
```

Die Komponente bekommt `config`, `size` (in Rasterzellen), `editing`, `report(status)` für
den Zustand in der Kopfzeile und `setConfig(patch)`, wenn ihr Inhalt Einstellung ist (etwa
eine Aufgabenliste). Ihre Daten holt sie selbst über die API ihres Moduls; Rahmen, Laden,
Fehlergrenze, Grössen und Anordnung übernimmt das Dashboard.

**Steckplätze.** Ein System-Modul (`kind: 'system'`) zeigt sich nicht als App, sondern
belegt einen Teil der Hülle: `slots: { home: () => import('./pages/DashboardHome.svelte') }`.
Es gibt vier Steckplätze. Belegt ein Modul einen davon nicht, gilt Folgendes:

| Steckplatz | Wo | Wenn frei |
|---|---|---|
| `home` | die Startseite `/dashboard` | die Apps als Karten |
| `header-start` | Kopfzeile, hinter dem Reiter der App (der Desktop zeigt hier seine Fenster) | nichts |
| `header-end` | Kopfzeile, vor Helligkeit und Konto | nichts |
| `overlay` | über dem Inhalt, unter der Kopfzeile | keine Fenster |

`home` liest [`DashboardPage.svelte`](../../core/frontend/shell/DashboardPage.svelte), die
anderen drei zeichnet [`SlotOutlet.svelte`](../../core/frontend/shell/SlotOutlet.svelte)
in der Hülle. Scheitert ein Teil beim Laden oder Zeichnen, bleibt nur sein Platz leer, und
die Kopfzeile bleibt bedienbar. `home` und `overlay` gehören einem Modul: Belegen zwei
denselben, gilt das mit dem kleineren `order`. `header-start` und `header-end` nehmen alle
nebeneinander, nach `order` (`modules.slots(name)`), jedes mit eigener Fehlergrenze — so
stehen Taskleiste und „Support“ vom Desktop und die Aufgaben vom Server in einer Reihe.

**Beiträge zu Seiten anderer Module.** Seit Core 1.0.2. Eine Modulseite kann einen Platz
anbieten, den andere Module füllen — ohne sie zu kennen: die Seite des CRM für eine
Organisation zeichnet `<Contributions name="crm.organization" props={{ organizationId: id }} />`
([`Contributions.svelte`](../../core/frontend/shell/Contributions.svelte)), die Tickets melden
dafür `contributions: { 'crm.organization': () => import('./components/OrganizationTickets.svelte') }`
an. Die Komponente bekommt die Props der Seite. Mehrere Beiträge stehen nach `order`
untereinander, jeder mit eigener Fehlergrenze; ein abgeschaltetes Modul trägt nichts bei.
Der Name eines Platzes beginnt mit dem Modul, das ihn anbietet (`crm.…`), und steht in dessen
Doku.

**Spalten und Filter für Listen anderer Module.** Seit Core 1.3. Wie die Beiträge, nur als
Beschreibung: `listFields: { 'crm.leads': [{ key: 'kampagne', label: 'kampagnen.field.campaign',
column: 'attributes.kampagnen.utm_campaign' }] }`. Die Liste holt sie mit
`modules.listFields('crm.leads')`, zeigt den Wert als Spalte (`listFieldValue(row, column)`) und
filtert am Server danach (Filter „enthält“, `filter: 'none'` nur Spalte). Der Wert steht meist in
einer JSON-Spalte, die das anbietende Modul freigibt (`json_filter`) und das beitragende über
dessen `public/` füllt — beim CRM `Organization.attributes` mit `set_organization_attributes()`.

**Seiten für Portal-Konten.** `kind: 'portal'` meldet Seiten für Kunden an (Core 1.0.2,
[Portal-Konten](../backend/portal-konten.md)): sie stehen nicht im App-Menü, und ein
Portal-Konto sieht nur sie — die Hülle leitet es nach `href` (`modules.portalHome(user)`).

## Fensterarten

Seit Core 1.0.2. Ein Modul meldet `windows: WindowDefinition[]` an
([`windows.ts`](../../core/frontend/shell/windows.ts)), ganz ähnlich wie Widgets:

```ts
windows: [
  {
    kind: 'desktop.link', // Modulname vorn, eindeutig
    title: 'Webseite',
    icon: 'Globe',
    size: { width: 960, height: 620 },
    load: () => import('./windows/LinkWindow.svelte')
  }
]
```

Die Komponente bekommt `params`, `setTitle(title)`, `setAction(action)` und `close()`.
`setAction({ label, run, highlight })` setzt einen kleinen Knopf neben den Titel (`null` nimmt ihn
weg) — `desktop.link` zeigt so „Zu … springen“, wenn es mit `windowManager.openLink({ …, jump })`
geöffnet wurde ([Verbindungen](../backend/verbindungen.md#zur-stelle-in-der-app)). Geöffnet wird über den
Fenster-Zustand im Core
([`windowManager.svelte.ts`](../../core/frontend/shell/windowManager.svelte.ts)), nie über
das Modul, das zeichnet:

```ts
import { windowManager } from '#core/shell/windowManager.svelte.ts';

if (windowManager.available) {
  windowManager.open({ id: 'link-7', kind: 'desktop.link', title: 'OpenMoto', params: { url } });
}
windowManager.openPage({ href: '/crm', title: 'CRM', icon: 'Users' });
```

- **`id`** entscheidet, ob ein Fenster neu aufgeht. Dieselbe `id` holt das offene Fenster nach
  vorn und übernimmt neue `params`.
- **`openPage`** nimmt die eine Fensterart mit `opensPages: true`. Gibt es keine, navigiert es
  einfach.
- **`openLink({ url, title })`** nimmt die eine Fensterart mit `opensLinks: true`. Gibt es keine,
  öffnet es einen neuen Tab. So muss niemand die Fensterart eines anderen Moduls beim Namen
  kennen.
- **`available`** ist wahr, wenn ein Modul `overlay` belegt. Ohne das sollte kein Knopf „Im
  Fenster öffnen“ zu sehen sein.

`collectWindows` wirft bei einer doppelten Art, bei einer ohne Modulnamen vorn und bei einer
zweiten mit `opensPages` oder `opensLinks`.

**Eingebettet.** Läuft die App im iframe derselben Herkunft (eine Seite im Fenster),
zeichnet die Hülle weder Kopfzeile noch `overlay` (`isEmbedded()`).

## Erweiterungen

Eine Erweiterung (`modules/<modul>/extensions/<name>/`) meldet sich in
`frontend/extension.ts` an, wie ein Modul:

```ts
modules.register({
  id: 'dashboard.zitat',   // <modul>.<name>
  label: 'Zitat des Tages',
  icon: 'MessageSquare',
  href: '',
  order: 100,
  kind: 'system',          // nicht im App-Menü
  extends: 'dashboard',
  widgets: [{ type: 'dashboard.zitat.heute', … }]
});
```

Was sie beiträgt, gilt nur, solange der Server sie und ihr Modul als eingeschaltet meldet
(`enabledIds()` in `core/frontend/api/modules.ts`). Die Vorsilbe ihrer Widgets und Fenster ist
ihre Kennung (`dashboard.zitat.`).

**Seiten und Seitenleiste:** Seiten in `extensions/<name>/routes/` erscheinen unter dem Modul und
gehören in `pages` (`['/crm/nocodb']`); Einträge für die Seitenleiste des Moduls kommen über
`sideGroups` (`{ crm: () => SideGroup[] }`), die das Layout mit `modules.sideGroups('crm')` holt.
Einträge können ein Menü, Umbenennen und Sortieren mitbringen
([Menü je Eintrag](designrichtlinie.md#seitenrahmen)).

**Geschaltet** wird in den Einstellungen ihres Moduls: Das Modul nennt seine Einstellungsseite
(`settingsHref: '/crm/einstellungen'`) und setzt dort `<ModuleExtensions module="crm" />` vor
die Beiträge der Erweiterungen (`<Contributions name="crm.settings" />`). Warum:
[Funktionen als Erweiterungen](../konzept/erweiterungen.md).

## Store-Quellen

Ein Modul bietet im [Store](../module/store/index.md) an, was es installieren kann, mit
`storeSources` ([`store.ts`](../../core/frontend/shell/store.ts)):

```ts
storeSources: [{
  id: 'libreworkspace.apps',      // Modulname vorn
  label: 'Server-Apps',
  kinds: ['server-app'],
  load: async () => [/* StoreItem: key, kind, label, summary, state, … */],
  install: async (item, { force }) => ({ follow: 'task', message: '…' }),
  uninstall: async (item) => ({ follow: 'task', message: '…' }),
  open: (item) => openApp(item)
}]
```

- **`follow`** sagt, was danach geschieht: `restart` (ein Auftrag des Installers, `jobId`),
  `task` (eine Aufgabe auf dem Server) oder `done`.
- **Rückfrage:** Braucht eine Aktion eine Rückfrage, wirft die Quelle `StoreConfirmError`.
  Der Store fragt und ruft `install` noch einmal mit `{ force: true }` auf.
