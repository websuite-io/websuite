# Einstellungen neu bauen, Anmeldeseite reparieren

Umbauplan. Jeder Schritt ist für sich abschliessbar, und nach jedem läuft die App.

---

## Warum

Die Einstellungsseite ist über die Zeit zu einer 443-Zeilen-Rolle mit vier unverbundenen Themen
geworden — und mit **drei verschiedenen Speicher-Mustern** auf einer Seite:

| Was | Wann gespeichert | Wohin |
|---|---|---|
| Helligkeit | sofort beim Klick | nur `localStorage` |
| Akzentfarbe | sofort beim Klick | nur `localStorage` |
| Design | sofort lokal, Server erst auf „Für alle Geräte sichern" | beides |
| Punktabzüge | auf Knopfdruck | `user_settings` |

Dazu kommen echte Fehler (siehe unten) und eine Anmeldeseite, die sich auf breiten Bildschirmen
über 1400 px zieht.

Vorbild für die Bedienlogik ist eine LearningSuite-Oberfläche: Kopf mit Speichern-Knopf, Reiter,
je Abschnitt „Änderungen verwerfen". Gestaltung und Komponenten kommen aus diesem Projekt und
aus shadcn-svelte.

### Entschieden

| Frage | Entscheidung |
|---|---|
| Wann wirken Änderungen? | **Explizit speichern**, je Abschnitt verwerfen |
| Gliederung | **Reiter** |
| Verstreutes einsammeln | **Akzentfarbe, Mikrofon/Kamera, Spracherkennung** |
| Sicherung | **Jetzt richtig bauen** — Export- und Import-Endpunkt im Backend |
| Konto | **Mit Passwortwechsel** — braucht einen neuen Endpunkt |

---

## Was kaputt ist

Alles nachgeprüft, nicht vermutet.

### 1. Die Sicherung lügt

`src/lib/local/backup.ts:1` (gelöscht; heute [`account.py`](../../../core/backend/platform/account.py)) importierte direkt `./idb` statt über
die Datenschicht `$lib/supabaseClient`. In `.env` steht `PUBLIC_TEXTFLOW_BACKEND=server`, also
läuft alles über `restClient` nach Django und IndexedDB ist leer.

- **Export** liefert ~300 Bytes mit dreizehn leeren Arrays — und die Oberfläche meldet
  „Sicherung heruntergeladen."
- **Import** bestätigt destruktiv „Alle Skripte, Fortschritte und Aufnahmen werden ersetzt",
  ruft dann `clearAll()` auf der ungenutzten Browser-Datenbank, schreibt dorthin und lädt neu.
  Auf dem Schirm steht danach alles wie vorher.
- Der Begleittext der Karte („Alles liegt in diesem Browser") ist seit dem Serverumzug in jedem
  Satz unwahr.

Serverseitig gibt es **keinen** Export-Endpunkt. Es gibt nur
[`core/backend/platform/management/commands/import_backup.py`](../../../core/backend/platform/management/commands/import_backup.py),
ein CLI-Kommando, das genau dieses Dateiformat liest.

### 2. „Gesichert" erscheint auch bei Fehlschlag

`persistTheme` in der Einstellungsseite loggt den Fehler nur auf die Konsole und gibt
`Promise<void>` zurück. `DesignSettings.save()` setzt daraufhin `saved = true` bedingungslos.
Bei Netzwerkausfall steht „Gesichert" auf dem Knopf.

### 3. Die Anmeldeseite hat bereits `max-w-sm`

Die Breite kommt nicht von einer fehlenden Klasse, sondern aus
[`src/app.css:288-292`](../../../core/frontend/design/app.css#L288-L292):

```css
@media (width >= 96rem) {
  .container { max-width: 1400px; }
}
```

Dieser Block steht **ausserhalb jedes `@layer`** — zwischen dem Ende von `@theme inline` und
`@layer base`. Ungelayertes CSS schlägt `@layer utilities` unabhängig von Spezifität und
Reihenfolge. Ab 1536 px Fensterbreite gewinnt also `1400px` gegen jedes `max-w-*` auf demselben
Element.

Betroffen sind drei Seiten: `login/+page.svelte:37` (`max-w-sm`),
`scripts/import/+page.svelte:235` (`max-w-5xl`), `practice/+page.svelte:207` (`max-w-3xl`).
`settings` entgeht dem zufällig, weil es `max-w-4xl` **ohne** `container` benutzt.

### 4. Toter Code

- `aiMessage`, `savingAI`, `settings` in der Einstellungsseite werden nie gelesen — Narben eines
  entfernten KI-Abschnitts. Der `UserSettings`-Import hängt nur an `settings`.
- `spelling_penalty` ist ein Modellfeld **ohne Oberfläche und ohne Leser**. Es wird nur an drei
  Stellen als Festwert `0.5` in ein Objekt geschrieben; die Bewertung liest es nie.
- `ai_provider_settings` steht in der Tabellen-Whitelist und gibt damit `api_key` im Klartext an
  den Browser — genau das, was der Docstring des Modells ausschliesst
  („The keys live here and never leave the server").
- `src/routes/register/` ist ein leeres Verzeichnis.

### 5. Kleinkram mit Wirkung

- Erfolg/Fehler wird per `message.includes('erfolgreich')` unterschieden.
- Der Ladefehler setzt `message`, gerendert wird es aber **im Punktesystem-Formular**.
- Die Backup-Karte liegt **ausserhalb** des `max-w-4xl`-Containers (wird fensterbreit) und
  ausserhalb von `{#if loading}`.
- `min-h-screen` in der Seite plus `min-h-[calc(100vh-3.5rem)]` am Layout-`<main>` ergibt eine
  Bildlaufleiste ohne Inhalt.
- Ein `<style>`-Block mit `:global(body){margin:0;padding:0}` in der Route — das macht Tailwinds
  Preflight schon.
- Vier Seiten liefern ein **zweites `<main>`** innerhalb des `<main>` aus dem Layout: `login`,
  `dashboard`, `practice`, `scripts/import`. Ungültiges HTML.

---

## Der Widerspruch, den der Plan auflöst

Explizites Speichern und ein Design-Editor, der sofort zeigt, was man einstellt, schliessen sich
scheinbar aus. Die Auflösung sind **drei Ebenen statt zwei**:

| Ebene | Wo | Wofür |
|---|---|---|
| Vorschau | eingehängtes `<style id="modulstack-design">` | was man **jetzt** sieht |
| Vorab-Kopie | `localStorage['design-theme']` | kein Aufblitzen beim Laden |
| Wahrheit | `user_settings.theme` | was **gilt** |

Die Regel, die auch so in der Oberfläche steht:

> **Darstellung wirkt sofort auf dem Schirm, wird aber erst beim Speichern festgeschrieben.**

Konkret:

- `setTheme()` schreibt künftig nach **`design-theme-draft`**, nicht mehr nach `design-theme`.
- `design-theme` spiegelt den Server und wird **nur beim Speichern** aktualisiert.
- `src/app.html` liest weiter nur `design-theme` — ein liegengelassener Entwurf wird nie
  gezeichnet, es blitzt nichts auf.
- Beim Betreten der Seite wird ein vorhandener `design-theme-draft` wiederhergestellt, der
  Abschnitt startet als „geändert", und ein `Alert` sagt „Ungespeicherte Design-Änderungen von
  vorher wiederhergestellt." Damit ist „Tab zugemacht mitten im Bearbeiten" wiederholbar statt
  still verloren.
- Speichern löscht `design-theme-draft` und schreibt `design-theme`.
- „Änderungen verwerfen" setzt zurück **und ruft `applyTheme()`** — die Seite schnappt sichtbar
  zurück. Genau das ist die richtige Rückmeldung: Man sieht, was man wegwirft.

**Dieselbe Regel für Helligkeit und Akzentfarbe.** Sonst hätte die Seite zwei Versprechen für
Dinge, die nebeneinander stehen.

Der Kopfzeilen-Umschalter im Layout bleibt davon unberührt und wirkt weiter sofort — dort ist
kein Speichern-Knopf in Sicht. Dafür bekommt [`core/frontend/design/theme.ts`](../../../core/frontend/design/theme.ts)
ein getrenntes `set()` (anwenden) und `persist()` (festschreiben):

- Kopfzeilen-Knopf ruft `set()` **und** `persist()`.
- Einstellungsseite ruft nur `set()`; das Festschreiben macht der Speichern-Knopf.

Ein Store, zwei Aufrufer, zwei Richtlinien — und die Richtlinie gehört dem Aufrufer, nicht dem
Store. Das gehört als Kommentar in `theme.ts`.

**Nebenbei fällt die `{}`-Zweideutigkeit.** `designTheme.svelte.ts` begründet ausführlich, warum
`{}` vom Server nichts überschreiben darf — und genau daran scheitert „ein geleertes Design auf
andere Geräte bringen". Weil `design-theme` jetzt den Server *spiegelt* statt mit ihm zu
konkurrieren, wird `initTheme` trivial: **der Server gewinnt immer.** Damit „nie gesichert" von
„bewusst leer" unterscheidbar wird, braucht es ein Feld dafür:

```python
# backend/scripts/models.py, UserSettings
# `{}` im JSON-Feld heisst zweierlei: nie gesichert, oder bewusst geleert.
# Django kennt keinen dritten Zustand, also steht er hier daneben.
theme_saved_at = models.DateTimeField(null=True, blank=True)
```

`null` = nie gesichert, Zeitstempel = gesichert (auch wenn leer). Nebennutzen: Die Oberfläche
kann „zuletzt gesichert am …" zeigen.

---

## Die Reiter

| # | Reiter | Inhalt | gespeichert |
|---|---|---|---|
| 1 | **Darstellung** | Helligkeit (System/Hell/Dunkel), Akzentfarbe, Design-Editor | Konto |
| 2 | **Üben** | Bewertung (4 Werte), Spracherkennung (Engine, Whisper-Modell) | Konto |
| 3 | **Geräte** | Mikrofon, Kamera | **nur dieses Gerät**, sofort |
| 4 | **Daten** | Sicherung herunterladen und einlesen | Handlungen |
| 5 | **Konto** | Benutzername, Passwort ändern, Abmelden | eigenes Formular |

**Reihenfolge = Häufigkeit mal Harmlosigkeit.** Darstellung zuerst, weil dort die Live-Vorschau
lebt und man beim Betreten sehen soll, dass diese Seite ihr eigenes Versuchsfeld ist. Daten weit
hinten, weil Import destruktiv ist. Konto zuletzt, wie überall.

**Nur Darstellung und Üben gehören dem Speichern-Knopf** — beides Spalten *einer* Zeile
`user_settings`, also ein einziges `PATCH`. Keine Teilerfolge, keine Reihenfolge. Die anderen
drei: Geräte wirkt sofort und sagt das in einem Satz, Daten sind Handlungen, Konto hat ein
eigenes Formular. Ein Passwortwechsel darf nicht in einem Sammelspeichern untergehen.

Der Knopf bleibt trotzdem auf allen Reitern stehen, dort aber deaktiviert — ein Knopf, der je
Reiter verschwindet, lässt den Kopf springen.

**Helligkeit steht bewusst über dem Design-Editor.** Dessen Hinweistext sagt „oben umschaltbar"
und zeigt heute auf eine andere Karte. So stimmt er wieder, und zwar örtlich.

**Reiterzustand in der Adresse** (`?tab=geraete`), gesetzt mit
`goto(url, { replaceState: true, noScroll: true, keepFocus: true })`. Drei Gründe: Die
Sprechübung soll künftig „Mikrofon einstellen" direkt verlinken können, der Zurück-Knopf soll
funktionieren, und ein Neuladen soll nicht auf Reiter 1 zurückfallen.

Die Reiterleiste nutzt die `tabs`-Komponente, übernimmt aber die **Optik** von
`ScriptModeSwitcher.svelte` (seit Core 0.8 entfernt) (`-mx-1
overflow-x-auto pb-1`, aktiv `secondary` + `font-semibold shadow-xs`, inaktiv `ghost` +
`text-muted-foreground`), damit die App nicht zwei Reiter-Aussehen hat.

---

## Das Speicher-Modell

### Der Entwurfs-Store

Neu: **`core/frontend/platform/settingsDraft.svelte.ts`**

```ts
/**
 * Was auf dem Schirm steht, gegen das, was gesichert ist.
 *
 * Zwei Kopien derselben Felder und ein Vergleich - nicht ein Haufen
 * `changed`-Flags. Ein Flag kann lügen: es bleibt stehen, wenn man einen Wert
 * hin- und zurückstellt. Ein Vergleich nicht.
 */
export interface AccountSettings {
  brightness: 'system' | 'light' | 'dark';
  accent: Accent;
  theme: DesignTheme;
  wrong_word_penalty: number;
  missing_word_penalty: number;
  extra_word_penalty: number;
  success_reward: number;
  speech_engine: 'auto' | 'webspeech' | 'local';
  whisper_model: string;
}

/** Abschnitte, damit „Änderungen verwerfen" etwas zum Verwerfen hat. */
export const SECTIONS = {
  brightness: ['brightness'],
  accent: ['accent'],
  design: ['theme'],
  grading: ['wrong_word_penalty', 'missing_word_penalty',
            'extra_word_penalty', 'success_reward'],
  recognition: ['speech_engine', 'whisper_model']
} as const;
```

Hält `saved` und `draft`, beide `AccountSettings`, und bietet:

```ts
dirtyFields(): Set<keyof AccountSettings>
isDirty(section?: SectionId): boolean
discard(section: SectionId): void   // draft[feld] = saved[feld], dann anwenden
reset(): void
markSaved(): void                    // saved = structuredClone(draft)
```

Der Vergleich braucht eine eigene `equal()`-Hilfe, die Objekte nach **sortierten Schlüsseln**
vergleicht. `JSON.stringify` auf einem `$state`-Proxy ist bei `theme` nicht verlässlich, weil
`setColor`/`clearColor` in `designTokens.ts` Schlüssel in beliebiger Reihenfolge einfügen und
löschen.

> **Die wahrscheinlichste Fehlerquelle des ganzen Umbaus:** `mode` (hell/dunkel, abgeleitet aus
> der Helligkeit) ist eine **Ansicht**, keine Einstellung, und darf **nicht** in `dirty`
> eingehen. `brightness` dagegen schon. Diese beiden auseinanderzuhalten ist der Punkt, an dem
> es schiefgeht.

### Der Speichern-Knopf: fünf Zustände

Ein abgeleiteter `status`, kein Flickwerk aus `saving`/`saved`/`message`:

| Zustand | Bedingung | Darstellung |
|---|---|---|
| `clean` | nichts geändert | `disabled`, „Speichern" |
| `dirty` | n Abschnitte geändert | aktiv, „Speichern" + Badge mit der Zahl; daneben `ghost` „Alles verwerfen" |
| `saving` | Anfrage unterwegs | `disabled`, Spinner, „Speichert…" |
| `saved` | ohne Fehler zurück | `Check` + „Gespeichert", 2,5 s, dann `clean` |
| `error` | mit Fehler zurück | bleibt aktiv, „Nochmal speichern"; darüber `Alert variant="destructive"` mit der **echten** Meldung |

Der Timer für den Rückfall von `saved` auf `clean` wird **bei jeder neuen Änderung gelöscht**.
Heute bleibt `saved = true` stehen, bis die Komponente neu gebaut wird.

Dabei stirbt der Fehler aus Punkt 2 mit — die Signatur muss sich ändern:

```ts
// vorher: der Aufrufer muss raten, ob es geklappt hat
onpersist: (theme: DesignTheme) => Promise<void>;
// nachher
onpersist: (theme: DesignTheme) => Promise<{ ok: boolean; message?: string }>;
```

Nach dem Umbau braucht `DesignSettings` diese Prop gar nicht mehr: Speichern gehört der Seite.

Der Kopfbereich wird sticky, passend zur Navigationsleiste (`h-14`, `z-50`):

```svelte
<div class="sticky top-14 z-40 -mx-8 border-b bg-background/95 px-8 py-4
            backdrop-blur supports-[backdrop-filter]:bg-background/60">
  <div class="flex flex-wrap items-start justify-between gap-4">
    <div class="space-y-1">
      <h1 class="text-3xl font-bold tracking-tight">Einstellungen</h1>
      <p class="text-muted-foreground">…</p>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      {#if draft.isDirty()}
        <Button size="sm" variant="ghost" onclick={discardAll}>
          <RotateCcw size={16} />Alles verwerfen
        </Button>
      {/if}
      <Button size="sm" disabled={status !== 'dirty'} onclick={save}>…</Button>
    </div>
  </div>
  <Tabs.List>…</Tabs.List>
</div>
```

Die Reiterleiste steckt mit im sticky Block — so ist der Speichern-Knopf nie ausser Reichweite,
was der Punkt eines seitenweiten Speicherns ist.

### „Änderungen verwerfen" je Abschnitt

Neu: **`core/frontend/platform/SettingsSection.svelte`**

```svelte
<script lang="ts">
  interface Props {
    title: string;
    description?: string;
    /** Zeigt den Verwerfen-Knopf und die Marke „geändert". */
    dirty?: boolean;
    ondiscard?: () => void;
    children: Snippet;
  }
</script>

<section class="space-y-4">
  <div class="flex flex-wrap items-start justify-between gap-2">
    <div class="space-y-1">
      <h2 class="text-lg font-semibold tracking-tight">{title}</h2>
      {#if description}<p class="text-sm text-muted-foreground">{description}</p>{/if}
    </div>
    {#if dirty}
      <!-- Der Speichern-Knopf oben sagt nicht, *was* er schreiben wird.
           Diese Marke sagt es, und der Knopf daneben nimmt es zurück. -->
      <div class="flex items-center gap-2">
        <Badge variant="secondary">geändert</Badge>
        <Button size="sm" variant="ghost" onclick={ondiscard}>
          <RotateCcw size={15} />Änderungen verwerfen
        </Button>
      </div>
    {/if}
  </div>
  {@render children()}
</section>
```

Ersetzt zugleich die **sechs** handgeschriebenen Abschnittsköpfe in `DesignSettings.svelte` und
die zwei `rounded-lg border bg-card p-5`-Kästen in der Einstellungsseite.

### Reiterwechsel und Verlassen

**Reiterwechsel tut nichts.** Der Entwurf lebt auf der Seite, Reiter sind nur Sichtbarkeit. Eine
Frage „verwerfen?" wäre eine Lüge, weil nichts verworfen wird. Stattdessen trägt jeder Reiter mit
geändertem Inhalt einen Punkt:

```svelte
<Tabs.Trigger value="darstellung">
  Darstellung
  {#if draft.isDirty('brightness') || draft.isDirty('accent') || draft.isDirty('design')}
    <span class="ml-1.5 size-1.5 rounded-full bg-primary" aria-label="geändert"></span>
  {/if}
</Tabs.Trigger>
```

**Verlassen** über zwei Mechanismen. `beforeNavigate` muss `cancel()` **synchron** rufen, der
Bestätigungsdialog ist aber ein Versprechen — also abbrechen und danach selbst weiterfahren:

```ts
import { beforeNavigate, goto } from '$app/navigation';

let leaving = false;

beforeNavigate((nav) => {
  if (leaving || !draft.isDirty() || nav.type === 'leave') return;
  nav.cancel();
  void (async () => {
    const go = await confirmAction({
      title: 'Einstellungen verlassen',
      description: 'Die ungespeicherten Änderungen gehen dabei verloren.',
      confirmLabel: 'Verlassen',
      destructive: true
    });
    if (!go || !nav.to) return;
    leaving = true;
    await goto(nav.to.url);
  })();
});
```

Für Neuladen und Tab-Schliessen bleibt nur der Browserdialog — und der wird **nur bewaffnet,
wenn wirklich etwas offen ist**, sonst kostet er den Back-Forward-Cache und nervt bei jedem
Neuladen:

```svelte
<svelte:window onbeforeunload={(e) => {
  if (!draft.isDirty()) return;
  e.preventDefault();
  return '';  // Chrome braucht beides
}} />
```

---

## Was wohin wandert

> **Ans Konto, wenn der Wert auf jedem Rechner dasselbe bedeutet.
> Aufs Gerät, wenn er nur hier etwas benennt.**

### Neue Spalten in `UserSettings`

| Feld | Typ | heute | warum ans Konto |
|---|---|---|---|
| `brightness` | `CharField('system'\|'light'\|'dark')`, Vorgabe `'system'` | `localStorage['theme']` | „dunkel" heisst überall dunkel |
| `accent` | `CharField`, Vorgabe `'orange'` | `localStorage['accent']` | „orange" heisst überall orange |
| `theme_saved_at` | `DateTimeField(null=True)` | — | siehe oben |
| `speech_engine` | `CharField('auto'\|'webspeech'\|'local')`, Vorgabe `'auto'` | Sitzungszustand | ein Wunsch, keine Fähigkeit |
| `whisper_model` | `CharField`, Vorgabe `onnx-community/whisper-base` | Sitzungszustand | **der grösste Einzelgewinn** |

**`brightness` ans Konto repariert nebenbei einen Fehler.** `theme.ts` speichert heute nur
`'light'|'dark'`; wer einmal geklickt hat, erreicht „folge dem System" **nie wieder**. Mit drei
Werten und einer `RadioGroup` ist „System" ein echter Zustand. Dafür nötig:

- `src/app.html` muss den dritten Wert kennen: aus
  `theme === 'dark' || (theme !== 'light' && matchMedia(…).matches)` wird
  `theme === 'dark' || ((theme === 'system' || !theme) && matchMedia(…).matches)`.
- Es braucht einen `matchMedia('(prefers-color-scheme: dark)')`-`change`-Horcher, den es heute
  **nirgends** gibt. Ohne ihn folgt „System" dem System nur beim Laden.

**`whisper_model` ans Konto** ist der grösste spürbare Gewinn: Heute ist es reiner
Sitzungszustand — ein 250-MB-Modell muss man nach **jedem** Neuladen neu wählen.

**Spracherkennung ans Konto, aber als Wunsch.** Die *Verfügbarkeit* ist gerätegebunden (Web
Speech fehlt in Firefox), und `engineChoice: 'auto'` modelliert das schon richtig: Das Konto hält
den Wunsch, die Seite löst ihn gegen das auf, was dieser Browser kann.

### Bleibt auf dem Gerät: Mikrofon und Kamera

Nicht aus Bequemlichkeit. Ein `MediaDeviceInfo.deviceId` ist kein Gerätename, sondern eine **pro
Origin und pro Browserprofil gesalzene Kennung**. Auf einem anderen Rechner ist sie nicht
ungenau, sondern **bedeutungslos** — und `getUserMedia` mit `exact` scheitert daran mit
`OverconstrainedError`. Die Begründung steht schon in
[`mediaDevices.svelte.ts:26-31`](../../../core/frontend/platform/mediaDevices.svelte.ts#L26-L31) und bleibt.

Was man *später* ans Konto geben könnte, ist das Geräte**label** („Yeti Nano") als Hinweis, damit
ein anderer Rechner nach Namen vorauswählt. Eine Annehmlichkeit für danach.

Dafür muss die Geräteüberwachung aus der Sprechübung heraus: `mediaDevices.startWatching()` läuft
heute nur dort. Der Reiter Geräte ruft es im `onMount`, `stopWatching()` im `onDestroy`.

### `spelling_penalty` — in drei Schritten weg

1. **Jetzt:** raus aus `src/lib/types.ts` und aus den drei Literalen, die es befüllen
   (`practice/+page.svelte`, `modules/scripts/frontend/pages/PracticePage.svelte`,
   `modules/scripts/frontend/pages/AudioPracticePage.svelte`).
2. **Jetzt:** raus aus `modules/scripts/backend/tables.py`. Ein Feld, das nichts liest, muss die API
   nicht anbieten.
3. **Später, eigener Schritt:** `RemoveField`-Migration.

Warum aufgeteilt: Eine gelöschte Spalte ist die einzige Änderung in diesem Plan, die ein
`git revert` nicht zurückholt. Und `import_backup` muss alte Dateien weiterlesen, in denen der
Schlüssel steht. Also: **lesen weiter, schreiben nicht mehr.**

### `AiProviderSettings` — Whitelist-Eintrag raus

Modell, Admin und der Backup-Import bleiben. Aber `ai_provider_settings` fliegt aus
`modules/scripts/backend/tables.py`. Das ist keine Aufräumerei, sondern ein Sicherheitsmangel: Der
Eintrag stellt `api_key` über HTTP einem Browser zur Verfügung.

Und **nicht** in den neuen Export aufnehmen: Eine Sicherungsdatei, die man herumgibt, soll keinen
API-Schlüssel tragen. Das ist eine bewusste Abweichung vom Format, das `import_backup` lesen
kann — gehört in einen Kommentar.

---

## Backend: drei Endpunkte

Neues Modul `core/backend/platform/account.py`, eingehängt als eigener Router — hält `api.py` beim
Tabellen-Dialekt.

### Passwortwechsel — `POST /api/auth/password`

```python
@auth_router.post("/password", auth=django_auth)
def change_password(request, body: dict = Body(...)):
    """
    Das alte Passwort wird abgefragt, obwohl die Sitzung gültig ist.

    Es ist das Einzige, was zwischen einem geliehenen, entsperrten Browser
    und einem übernommenen Konto steht.

    Keine Durchsatzbegrenzung: Einbenutzerbetrieb hinter einem Proxy. Steht
    hier, damit die Entscheidung nicht als Versehen gelesen wird.
    """
    from django.contrib.auth import update_session_auth_hash
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    if not request.user.check_password(body.get("current_password") or ""):
        raise HttpError(400, "Das aktuelle Passwort stimmt nicht.")

    new = body.get("new_password") or ""
    try:
        # Die Regeln stehen in AUTH_PASSWORD_VALIDATORS und damit an einem
        # Ort - samt deutschen Meldungen von Django.
        validate_password(new, request.user)
    except ValidationError as error:
        raise HttpError(400, " ".join(error.messages))

    request.user.set_password(new)
    request.user.save(update_fields=["password"])
    # Ohne das fliegt man aus der eigenen Sitzung: set_password dreht den
    # Session-Hash, und der Erfolg saehe aus wie ein Rauswurf.
    update_session_auth_hash(request, request.user)
    return {"ok": True}
```

### Export — `GET /api/account/export`

Das Grössenproblem ist echt: 200 MB je Aufnahme erlaubt, und Base64 bläht um 4/3. Eine
JSON-Datei mit Data-URLs lässt sich nicht im Speicher bauen. Deshalb **zwei Formate**:

**`?format=json`** — nur Metadaten. `StreamingHttpResponse` mit handgeschriebenem JSON, damit
nie ein vollständiges Dict entsteht:

```python
def chunks(user):
    yield '{"format":"modulstack-backup","version":2,'
    yield f'"exportedAt":{json.dumps(timezone.now().isoformat())},"data":{{'
    for index, (name, table) in enumerate(EXPORT_TABLES):
        yield ('' if index == 0 else ',') + json.dumps(name) + ':['
        first = True
        # .iterator(), nicht list(): bei 10 000 Versuchen ist das der
        # Unterschied zwischen „laeuft" und „der Server schwillt auf ein
        # Gigabyte an".
        for row in base_queryset(table, user).iterator(chunk_size=200):
            yield ('' if first else ',') + json.dumps(serialize(row, table))
            first = False
        yield ']'
    yield '},"files":[]}'
```

**`?format=zip`** — die Vorgabe in der Oberfläche. `backup.json` plus die echten Dateien unter
`media/<pfad>`. Gründe: keine Base64-Blähung, das Betriebssystem kann es öffnen.
`zipfile.ZipFile(tmp, 'w', compression=ZIP_STORED, allowZip64=True)` in eine temporäre Datei,
dann `FileResponse`. `ZIP_STORED`, weil WebM und DOCX schon komprimiert sind — Komprimieren
kostet nur Zeit. Vorher Plattenplatz prüfen, bei Mangel `HttpError(507)`.

> Abwägung: `zipstream-ngx` brächte echtes Streaming ohne temporäre Datei. Ein Export ist eine
> Handlung von einmal im Monat; 2 GB temporär für eine Minute sind billiger als eine ständige
> Abhängigkeit.

**`GET /api/account/export/estimate`** → `{"rows": {...}, "files": 18, "bytes": 1_480_000_000}`.
Drei `aggregate(Sum('file_size'))`-Aufrufe, und die Oberfläche kann **vor** dem Klick sagen „Die
Sicherung wird ungefähr 1,4 GB gross." Das ist der eigentliche Gewinn daran, es serverseitig zu
tun.

Format bleibt kompatibel zu `import_backup` (`format`/`version`/`core/data`/`files`), `VERSION` geht
auf 2, und `import_backup` akzeptiert künftig 1 **und** 2.

### Import — `POST /api/account/import`

Destruktiv, also wird die Destruktivität **im Protokoll** sichtbar, nicht nur in einem Dialog:

```
POST /api/account/import
  multipart: file=<backup.json|backup.zip>
             mode="merge"|"replace"
             confirm="<benutzername>"   # nur bei replace
```

- **`mode="merge"` ist die Vorgabe** und tut, was das Kommando heute tut: `update_or_create`,
  nichts wird gelöscht. Das ist der sichere Weg und der, den die Oberfläche zuerst anbietet.
- **`mode="replace"`** löscht zuerst die Zeilen dieses Benutzers, in derselben Transaktion.
  Verlangt `confirm == request.user.get_username()` — ein **getippter** Benutzername, kein
  Häkchen. Hier vernichtet ein Fehlklick alles.

Dafür braucht es ein Eingabefeld im Dialog, und `confirm-dialog` hat keines. **Eigenen Dialog
bauen** (`core/frontend/platform/ReplaceDataDialog.svelte`), nicht `confirm-dialog`
erweitern — der hat genau eine Aufgabe, und eine ist genug.

**`import_backup` wird wiederverwendet.** `Command.load()` benutzt `self` für nichts ausser dem
Methodensein — die Herauslösung ist ein glatter Schnitt. Neues Modul
`modules/scripts/backend/backup_io.py`:

```python
def restore(user, data, open_file, *, replace=False) -> dict[str, int]:
    """Was in `import_backup` stand, ohne Kommandozeile drumherum."""
```

`open_file: Callable[[str], bytes | None]` statt des `files`-Dicts — das Kommando gibt eine
Data-URL-Fassung, der Endpunkt eine ZIP-gestützte. Damit ist Base64 vom heissen Weg verschwunden.
Beide rufen `restore()`; **dass `test_import_backup.py` grün bleibt, ist der Beweis, dass der
Umzug mechanisch war.**

Antwort: `{"written": {...}, "mode": "...", "warnings": [...], "reload": true}`, damit die
Oberfläche „12 Skripte, 340 Abschnitte, 18 Aufnahmen" zeigen kann.

**Die Transaktion hat ein Loch, und es ist schon da:** `transaction.atomic()` rollt Zeilen zurück,
aber `recording.file.save()` schreibt Dateien, die davon unberührt bleiben. Nach einem Rollback
liegen Waisen auf der Platte. Abschwächung: geschriebene Pfade mitführen und im `except` löschen.

**Und: die lokalen Kopien müssen weg.** Nach einem Import sind `design-theme`, `accent` und
`theme` in localStorage veraltet. Der heutige Code lädt nur neu und lässt sie stehen — danach
läge das alte Design über dem importierten. Also `reload: true` in der Antwort, der Client löscht
die drei Schlüssel und **dann** `location.reload()`.

### Client-Seite

Neues Modul `core/frontend/api/account.ts` mit `changePassword`, `exportEstimate`, `exportUrl`,
`importBackup`. **Nicht** in die Supabase-Hülle pressen: Keine dieser Funktionen hat ein
Supabase-Gegenstück.

`csrfToken()` muss aus `core/frontend/api/restClient.ts` heraus in ein eigenes `core/frontend/api/csrf.ts` —
es ist heute modulprivat.

> **Die Falle bei Multipart:** Bei `FormData` **keinen** `Content-Type` setzen, sonst fehlt die
> Boundary. Der Fehler tarnt sich als „413" oder „keine Datei dabei". `restClient.ts` macht es
> bei `/media/upload` schon richtig — dem Muster folgen.

`src/lib/local/backup.ts` bleibt für `PUBLIC_TEXTFLOW_BACKEND=local`, aber der Aufruf aus der
Einstellungsseite geht über eine Weiche wie in `supabaseClient.ts`. Genau das ist der heutige
Fehler: `backup.ts` wurde beim Serverumzug schlicht vergessen.

---

## Komponenten nachholen

```
npx shadcn-svelte@latest add -y tabs field select radio-group collapsible sonner
```

| Komponente | Wofür |
|---|---|
| **tabs** | die fünf Reiter — `role="tablist"`, Pfeiltasten, `aria-controls`, Roving-Tabindex |
| **field** | die ~20 „Label + Feld + Erklärung"-Dreier; verdrahtet `aria-describedby` und `aria-invalid`, was die Handarbeit nie tut |
| **select** | Whisper-Modell, Mikrofon, Kamera — heute zweimal dasselbe rohe `<select>` kopiert |
| **radio-group** | Helligkeit (drei Möglichkeiten), Engine — heute als zwei Buttons verkleidet |
| **collapsible** | die Aufklapper im Design-Editor, es werden drei |
| **sonner** | Ergebnisse von Export, Import, Passwortwechsel |

**Nicht holen:** `checkbox` (nichts braucht eine), `item` (konkurriert mit dem bestehenden
`space-y-*`-Rhythmus), `switch` (nur wenn `exam_mode`/`capture_mode` wirklich kommen — sonst ein
dritter Umschalt-Dialekt neben `toggle-group` und `Button aria-pressed`).

**Regel für Toasts, damit es nicht ausufert:**
> Toast für das, was **ausser Sicht** fertig wird; inline für das, was dort fertig wird, wo man
> geklickt hat.

Der Speichern-Knopf behält also seine Inline-Rückmeldung. Export, Import und Passwortwechsel
enden, wenn man längst weggescrollt ist. `<Toaster />` kommt neben `<ConfirmDialog />` ins
Wurzel-Layout.

**Schon installiert und endlich benutzt — ohne npm-Lauf:**

- **alert** → ersetzt die `message.includes('erfolgreich')`-Prüfung und die handgebauten
  Hinweiskästen. Wird heute **nirgends** importiert.
- **separator** → zwischen Abschnitten im selben Reiter. Heute nirgends importiert.
- **skeleton** → ersetzt den handgedrehten `animate-spin`-Ring durch Platzhalter in
  Formular-Form, damit die Seite beim Laden nicht springt.

**Nach jedem `add`: `git diff src/app.css`.** Der Generator will dort Tokens ergänzen — und in
dieser Datei stehen das handgeschriebene `@theme inline`, der `@layer base`-Block mit
`dialog::backdrop` und künftig `@utility page-shell`. Das ist der einzige Ort, an dem der
Generator still etwas kaputtmachen kann.

---

## Anmeldeseite und die Kaskadenfalle

### Warum die naheliegenden Lösungen nicht halten

- **In `@layer utilities` verschieben** → unsere Regel stünde am Ende derselben Layer und gewänne
  bei gleicher Spezifität wieder gegen `.max-w-sm`.
- **In `@layer base`** → verlöre dann gegen *alle* Utilities, auch gegen Tailwinds eigene
  `.container`-Haltepunktgrenzen. Die Deckelung hörte still auf zu wirken: ein Rückschritt statt
  eines Konflikts.
- **`!important` auf den Seiten** → gewinnt, aber dann kann nie mehr etwas übersteuern.

### Die Lösung: zwei Elemente, zwei Aufgaben

Die Deckelung kommt von dem Element weg, auf dem die Inhaltsbreite sitzt. Dann kann der Konflikt
gar nicht mehr entstehen.

**1.** `src/app.css:280-292` ganz löschen (Kommentar und `@media`-Block).

**2.** Eine Utility, die *der Seitenrahmen ist*, ohne `.container` anzufassen:

```css
/*
 * Der Seitenrahmen: zentriert, gedeckelt, mit Innenabstand.
 *
 * Nicht als Erweiterung von `.container`. Diese Deckelung stand hier
 * ungelayert und schlug damit jedes `max-w-*` auf demselben Element - egal
 * wie spezifisch und egal in welcher Reihenfolge. Drei Seiten waren ab
 * 1536 px unbemerkt 1400 px breit. Als eigene Utility auf einem eigenen
 * Element kann der Konflikt gar nicht mehr auftreten: die Deckelung sitzt
 * aussen, die Inhaltsbreite innen.
 */
@utility page-shell {
  width: 100%;
  max-width: 1400px;
  margin-inline: auto;
  padding-inline: 2rem;
}
```

**3.** `core/frontend/shell/PageShell.svelte`, damit die nächste Seite es nicht falsch machen
*kann*:

```svelte
<script lang="ts">
  /**
   * Die Inhaltsbreite ist eine Prop, keine Klasse.
   *
   * Als Klasse sass sie auf demselben Element wie die 1400er Deckelung und
   * verlor still gegen sie. Hier sitzt sie auf einem Kind, und die Falle ist
   * nicht mehr erreichbar.
   */
  const WIDTHS = {
    sm: 'mx-auto w-full max-w-sm',
    md: 'mx-auto w-full max-w-3xl',
    lg: 'mx-auto w-full max-w-5xl',
    xl: 'mx-auto w-full max-w-4xl',
    full: 'w-full'
  } as const;

  let { width = 'full', class: klass = '', children }: Props = $props();
</script>

<div class="page-shell {klass}">
  <div class={WIDTHS[width]}>{@render children()}</div>
</div>
```

**4.** Sieben Aufrufstellen umstellen: `+layout.svelte` (Navigation, `full`), `dashboard`
(`full`), `modules/scripts/frontend/pages/ScriptLayout.svelte` (`full`), `scripts/import` (`lg`), `practice` (`md`),
`login` (`sm`), `settings` (`xl`).

**5.** Die Absicherung, die das Wiederkommen verhindert: ein neuer Test
`core/frontend/design/appCss.test.ts` liest `app.css` und stellt sicher, dass auf oberster Ebene nur
`@import`, `@theme`, `@layer`, `@utility`, `@custom-variant` und `:root`/`.dark`-Blöcke stehen —
keine freistehende Klassenregel. Zwanzig Zeilen, und diese Fehlerklasse kommt nicht wieder.
(Präzedenzfall für so ein Prüfskript gibt es mit `core/tools/palette-audit.mjs`.)

### Die Karte selbst

`max-w-sm` (384 px) ist für zwei Felder richtig — **nicht verbreitern.** Geändert wird:

- `min-h-[70vh]` → `min-h-dvh grid place-items-center`. Die Navigation rendert nur bei
  angemeldetem Nutzer, auf der Anmeldeseite ist also die volle Höhe da; `dvh` statt `vh` wegen
  der Adressleiste auf Mobilgeräten; `place-items-center` zentriert beide Achsen in einer
  Deklaration.
- **Eine Wortmarke über die Karte.** Ein nicht angemeldeter Besucher sieht heute nirgends den
  Produktnamen, weil die Navigation ausgeblendet ist. Also `<p class="text-xl font-bold">modulstack.app</p>`
  über der Karte; `CardTitle` bleibt „Anmelden".
- **Die Fehlermeldung** wird ein `Alert variant="destructive"` mit `role="alert"` statt eines
  stummen Absatzes. Mit `field` kommen `aria-invalid` und `aria-describedby` von selbst.
- Der deaktivierte Absenden-Knopf und die `busy`-Beschriftung bleiben. `autofocus` bleibt: eine
  eigene Anmeldeseite ist der eine Ort, an dem es richtig ist.

### Das doppelte `<main>`

Das Layout behält das einzige `<main>`, jede Seite benutzt `PageShell` (rendert ein `div`). Fällt
mit Schritt 0 zusammen ab.

Dazu in der Einstellungsseite: `min-h-screen` weg, `bg-background` weg (`@layer base` setzt es
schon auf `body`), der `<style>`-Block weg. Und `src/routes/register/` löschen.

---

## Reihenfolge

Nach jedem Schritt läuft die App.

- [x] **0 — Kaskade und `<main>`.** Reines Aufräumen, kein neues Verhalten. `app.css` (Block
      raus, `@utility` rein), `PageShell.svelte`, sieben Aufrufstellen, vier doppelte `<main>`,
      `appCss.test.ts`, `register/` löschen. Dazu in `settings`: `min-h-screen`, `<style>`-Block
      und die toten `aiMessage`/`savingAI`/`settings` samt dem nur daran hängenden Import.
      **Hier wird die Anmeldeseite schon schmal.** Prüfen bei 1920 und 2560 px.
- [x] **1 — Anmeldeseite fertig.** `Alert`, Wortmarke, `min-h-dvh grid place-items-center`.
      `alert` ist installiert, kein npm-Lauf nötig.
- [x] **2 — Komponenten nachholen.** Der `add`-Befehl, dann `git diff src/app.css` und
      `npm run check`. `<Toaster />` ins Layout. Keine Seite nutzt sie noch — der Schritt ist für
      sich grün.
- [x] **3 — Backend: Passwortwechsel.** Der kleinste der drei Endpunkte, keine Datenwanderung.
      Dazu `core/frontend/api/csrf.ts` (Herauslösung) und `core/frontend/api/account.ts`.
- [x] **4 — Migration der Kontofelder.** `AddField` für `brightness`, `accent`,
      `theme_saved_at`, `speech_engine`, `whisper_model`. `tables.py`: `spelling_penalty` raus,
      `ai_provider_settings` raus, die neuen rein. Keine Oberflächenänderung — die Spalten stehen
      nur bereit.
- [x] **5 — Der Entwurfs-Store.** `settingsDraft.svelte.ts` und `SettingsSection.svelte`, mit
      Vitest-Tests für `dirtyFields`/`discard`/`equal`. Noch nirgends eingebaut.
- [x] **6 — Einstellungsseite neu, Reiter für Reiter.** Gerüst (Kopf, Speichern-Knopf, Tabs,
      `beforeNavigate`) → **Üben** (der einfachste Abschnitt bewährt das Muster) → **Darstellung
      ohne Design-Editor** → **Geräte** → **Konto**. Die noch nicht umgezogenen Abschnitte
      bleiben so lange als sie selbst stehen.
- [x] **7 — Design-Editor ins Modell einhängen.** Der dreistufige Weg, `onpersist` mit Ergebnis,
      `design-theme-draft`, `initTheme` vereinfacht, `app.html` lernt `'system'`,
      `matchMedia`-Horcher. **Der heikelste Schritt, deshalb spät und allein.**
- [x] **8 — Spracherkennung am Konto wirksam machen.** `audio-practice` liest `engineChoice` und
      `whisperModel` aus `user_settings`; das rohe `<select>` fällt weg. **Hier verschwindet der
      grösste Einzelärger.**
- [x] **9 — Sicherung: Export.** `backup_io.py` (Umzug von `Command.load`), `account.py` mit
      `/export` und `/export/estimate`. `test_import_backup.py` muss grün bleiben.
- [x] **10 — Sicherung: Import.** `/import` mit `mode`/`confirm`, `ReplaceDataDialog.svelte`,
      Oberfläche im Reiter Daten, Weiche für den Browser-Modus.
- [x] **11 — Nachlese.** `spelling_penalty` aus `types.ts` und den drei Literalen; die
      `RemoveField`-Migration; `AiProviderSettings` als „nur Admin" dokumentieren.

---

## Risiken und Handprüfung

1. **Der Design-Editor im Dunkelmodus** — die wahrscheinlichste Fehlerquelle. `mode` hängt an der
   Helligkeit, und die zieht jetzt ans Konto. Prüfen: hell einstellen, Primärfarbe ändern,
   speichern, auf dunkel umschalten. Die hellen Werte dürfen nicht im Dunkeln gelten, und das
   Umschalten darf **nicht** „geändert" melden. `mode` ist eine Ansicht, keine Einstellung.
2. **`initTheme` wird heute dreimal gerufen** — Inline-Skript, Layout, Einstellungsseite. Der
   Aufruf in der Seite muss weg, sonst überschreibt das Laden den Entwurf. Prüfen: Farbe ändern,
   Reiter wechseln, zurückwechseln — die Farbe muss stehen.
3. **`core/frontend/design/designBootstrap.test.ts`** vergleicht das Inline-Skript aus `app.html`
   zeichenweise mit `themeToCss` und muss bei Schritt 7 mitgezogen werden.
4. **Der Export kann nicht ehrlich scheitern.** Ein `StreamingHttpResponse`, das in der Mitte
   abbricht, hat trotzdem 200 gesendet. Prüfen: Export mit mindestens einer echten Aufnahme,
   Datei im Editor öffnen, letztes Zeichen prüfen. Und ein Export, bei dem eine Datei auf der
   Platte fehlt — dort muss der Export den Eintrag überspringen und in `warnings` melden, nicht
   abbrechen.
5. **Rollback lässt Dateiwaisen.** Prüfen: Import einer absichtlich kaputten Datei (gültiger
   Kopf, defekte Zeile in der Mitte), danach `ls backend/media/recordings`.
6. **Nach einem Import sind die lokalen Kopien veraltet** — `design-theme`, `accent`, `theme` aus
   localStorage löschen, **dann** neu laden.
7. **Passwortwechsel und Sitzung.** Prüfen: Passwort ändern, dann **ohne Neuladen** ein Skript
   öffnen (muss gehen); danach neu laden; danach abmelden und mit dem neuen Passwort anmelden.
8. **Die Gerätewahl in der Sprechübung darf nicht brechen.** `DeviceSelect` auf `Select`
   umzustellen berührt die kritischste Seite. Prüfen: Mikrofon in den Einstellungen wählen,
   Sprechübung öffnen, aufnehmen — dasselbe Gerät. Und: Gerät abziehen, während die Auswahl offen
   ist.
9. **`beforeunload` nur bewaffnen, wenn etwas offen ist.** Prüfen: ohne Änderung neu laden (keine
   Frage), mit Änderung neu laden (Frage).
10. **CSRF bei Multipart** — `X-CSRFToken` setzen, bei `FormData` **keinen** `Content-Type`.
11. **Beide Betriebsarten durchspielen.** `PUBLIC_TEXTFLOW_BACKEND=local` muss weiter gehen,
    mindestens der Reiter Daten in beiden Modi.
12. **Reiter nur mit Tastatur** bedienen — alle fünf, speichern, verwerfen, ohne Maus.
13. **Nicht vergessen:** `+layout.svelte` liest beim Start heute nur `theme` vom Server. Sobald
    `brightness` und `accent` ans Konto wandern, muss es die mitlesen und anwenden — sonst gilt
    die Akzentfarbe auf einem zweiten Gerät erst nach einem Besuch der Einstellungsseite.
14. **Zwei Icon-Pakete.** `lucide-svelte ^0.562.0` (Bestand, 27 Dateien) und `@lucide/svelte
    ^1.50.0` (von den Registry-Komponenten benutzt) sind beide installiert und beide in Gebrauch.
    Nicht blockierend. Die Vereinheitlichung berührt 40+ Dateien und gehört **nicht** in diesen
    Umbau — nur notieren. Nebenbei: `@lucide/svelte` steht in `devDependencies`, obwohl
    Laufzeit-Komponenten daraus importieren.

---

## Verifikation

```
npm run check          # 0 Fehler, 0 Warnungen
npm run test
npm run build
npm run audit:palette  # 0 hartkodierte Palettenfarben
cd backend && .venv/bin/python -m pytest scripts
```

**Neue Tests:**

- `core/frontend/design/appCss.test.ts` — keine freistehende Klassenregel in `app.css`
- Entwurfs-Store — `dirtyFields`, `discard`, `equal` mit vertauschter Schlüsselreihenfolge
- Passwortwechsel in `modules/scripts/backend/test_api.py` — falsches aktuelles Passwort → 400, zu
  kurzes neues → 400, Erfolg → danach noch ein `GET /api/db/scripts` mit **200** (das ist der
  `update_session_auth_hash`-Test)
- Sicherungs-Rundlauf — exportieren, löschen, importieren, zählen

**Von Hand:** Anmeldeseite bei 1920 und 2560 px Fensterbreite.
