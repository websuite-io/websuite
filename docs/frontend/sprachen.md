# Sprachen

Die Oberfläche gibt es auf Deutsch und Englisch. Deutsch ist die Vorgabe und immer
vollständig; fehlt ein englischer Text, steht der deutsche da. Plan und Stand:
[Lizenzen, Einrichtung und zwei Sprachen](../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen).

## Texte schreiben

Kein Text steht fest im Markup. Jeder kommt über `t()`:

```svelte
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
</script>

<h1 class="text-2xl font-bold tracking-tight">{t('settings.title')}</h1>
<p>{t('license.accepted.text', { name: user, date, version })}</p>
```

- **`t()` ist reaktiv, solange es beim Zeichnen gerufen wird**: im Markup, in `$derived`
  oder in `$effect`. Wechselt die Sprache, zeichnet sich alles neu, ohne Neuladen. Ein Text,
  der einmal oben im Skript oder in einer Konstanten einer `.ts`-Datei berechnet wird,
  bleibt in der alten Sprache stehen. Dort steht deshalb der **Schlüssel** (`labelKey`),
  und `t()` wird erst im Markup gerufen.
- **Platzhalter** schreibt man `{name}`. Beide Sprachen müssen dieselben haben, das prüft
  ein Test. Zwei setzt `t()` von selbst ein: `{brand}`, den Namen des Produkts, und `{oidc}`,
  den Namen des Anmeldedienstes aus `product.json` (`oidc.name`, bei WebSuite „Libre
  Workspace“, ohne Angabe „Anmeldedienst“). So nennt kein Text des Core ein Produkt fest.
- **Mehrzahl** bekommt zwei Schlüssel (`….one`, `….other`), gewählt wird im Code.
- **Datum und Zahlen** laufen über `Intl` mit `language.locale`, nie mit festem `'de-DE'`.
- **Meldungen des Servers** (`detail`) kommen schon übersetzt — siehe [unten](#meldungen-des-servers).

## Wo die Texte des Core stehen

In [`core/frontend/i18n/messages/`](../../core/frontend/i18n/messages/), eine Datei je
Bereich (`common`, `shell`, `auth`, `settings`, `license`, `setup` …). Deutsch und Englisch
stehen in derselben Datei nebeneinander:

```ts
export const de = {
  'setup.title': 'Einrichtung'
};

export const en: Record<keyof typeof de, string> = {
  'setup.title': 'Setup'
};
```

`de.ts` und `en.ts` sammeln die Dateien ein. Fehlt ein englischer Schlüssel, meldet es
`svelte-check`. [`translate.test.ts`](../../core/frontend/i18n/translate.test.ts) prüft, dass
beide Sprachen dieselben Schlüssel und Platzhalter haben und keiner leer ist.

Schlüssel bestehen aus Punkten und camelCase und beginnen mit dem Bereich. Wörter, die
überall vorkommen (Speichern, Abbrechen, Schließen …), stehen unter `common.`.

## Texte eines Moduls

Ein Modul bringt seine Texte in `register()` mit, nur unter seiner Kennung:

```ts
import * as texte from './messages';

modules.register({
  id: 'crm',
  // …
  messages: { de: texte.de, en: texte.en }
});
```

**Auch die Felder der Anmeldung dürfen Schlüssel sein:** `description`, die `label` der
Unterseiten (`children`), `title` und `description` der Widgets und die Namen in
`backupLabels`. Die Hülle zeigt sie über `t()` an. Weil `t()` einen unbekannten Text
unverändert zurückgibt, funktionieren Module mit festen Texten weiter.

Ein Schlüssel ausserhalb von `crm.…` lässt `register()` scheitern. So kann ein Modul die
Texte des Core oder eines anderen Moduls nicht überschreiben. Englisch darf fehlen, dann
steht Deutsch da.

**Texte ersetzen darf nur das Produkt**, über eine seiner Erweiterungen
(`products/<produkt>/extensions/<name>/`): mit `overrides` statt `messages`, auch für Schlüssel
des Core. Der Schlüssel muss es geben, sonst scheitert `register()` — ein Tippfehler fiele
sonst still durch. Jeder andere Eintrag mit `overrides` scheitert ebenso.

```ts
modules.register({
  id: 'websuite.anmeldung',
  // …
  overrides: { de: { 'groups.oidcHint': '…' }, en: { 'groups.oidcHint': '…' } }
});
```

## Texte außerhalb von Svelte

Stand 25.10.2026 läuft jede Oberfläche der Module über `t()`. Was dabei gilt:

- **Hilfsdateien mit Tests** (reines `.ts`, Tests ohne Svelte-Laufzeit) importieren `t` nicht – sonst
  scheitern ihre Tests an `$state`. Sie geben einen **Schlüssel** zurück, mit Werten daneben
  (`{ key, vars }` oder `label`/`hint` plus `vars`), und übersetzt wird beim Anzeigen:
  `t(rule.hint, rule.vars)`. Fehler werfen sie als `new Error('<schlüssel>')`; die Seite zeigt
  `t(error.message)`. Ein Text, der kein Schlüssel ist (etwa vom Server), kommt dabei unverändert durch.
- **Namen in der Anmeldung** (`label` in `module.ts`, `children`, Fenstertitel, Widget-Titel und
  -Felder) dürfen Schlüssel sein; Registry, Dashboard und Desktop übersetzen sie. Eigene Namen aus
  Einstellungen → Module und Apps gehen vor.
- **Manifeste** (`module.json`, `extension.json`, Katalog) nennen Englisch daneben: `label_en`,
  `summary_en`, `description_en`. Die Oberfläche wählt mit `inLanguage(item, 'label')`, Rückfall
  Deutsch.
- **Bleibt deutsch:** Sprachdaten für die Auswertung deutscher Gespräche (Füllwörter, Zahlwörter),
  Beispiel- und Demodaten, gespeicherte Werte, die verglichen werden, Meldungen für Entwickler
  (Registry, Konsole).

## Meldungen des Servers

Seit Core 1.3.2 sagt der Server alles in der Sprache dessen, der fragt — Fehler der Endpunkte,
Djangos eigene Meldungen (Passwortregeln). Der deutsche Satz steht im Code und ist Schlüssel und
Rückfall, das Englische in `messages.py`:

```python
from core.backend.i18n import tr

raise HttpError(404, tr("Das Modul {name} gibt es nicht.", name=repr(name)))
```

```python
# modules/crm/backend/messages.py – neben der apps.py
en = {
    "Das Modul {name} gibt es nicht.": "There is no module {name}.",
}
```

- **Ein Katalog je App**: der des Core in `core/backend/i18n/messages.py`, sonst `messages.py`
  neben der `apps.py` jedes Moduls, jeder Erweiterung und Core-Erweiterung. Der Core findet sie
  über die App-Liste von Django.
- **`tr()` mit festem Text**, Werte als Platzhalter `{name}` — kein f-String, sonst findet ihn
  kein Katalog. Ein Test liest den Quelltext und meldet jeden `tr("…")` ohne Englisch oder mit
  anderen Platzhaltern: [`test_i18n.py`](../../core/backend/i18n/test_i18n.py) für den Core,
  `products/websuite/tests/test_websuite_meldungen.py` für die Module.
- **Welche Sprache:** die Seite schickt ihre in `Accept-Language` (`apiFetch`); der Server nimmt
  sie nach derselben Regel wie die Oberfläche. Mit API-Schlüssel oder MCP gilt die des Kontos.
  Ohne Kopf Deutsch. Ein Auftrag des Installers läuft in der Sprache dessen, der ihn startet.
- **Mails** in der Sprache des Empfängers: `with override(recipient_language(user)): …` — die
  seines Kontos, sonst die der Anfrage.
- **Warum der Server übersetzt** und keine Schlüssel schickt: Skripte, MCP und Mails haben keine
  Seite, die übersetzen könnte. Die Antwort bleibt `{"detail": "…"}`.
- **Warum Wörterbücher und nicht gettext:** `.po`/`.mo` brauchen `msgfmt` beim Bauen und wären ein
  zweiter Weg neben `messages.ts`.

## Welche Sprache gilt

1. die am Konto (`user_settings.language`, Einstellungen → Darstellung → Sprache, oder der
   erste Schritt der Einrichtung);
2. sonst die des Browsers: Deutsch, wenn er Deutsch meldet, sonst Englisch.

Wie bei Helligkeit und Akzent liegt eine Kopie im Browser (`localStorage.language`). Das
Inline-Skript in `src/app.html` setzt damit `lang` vor dem ersten Zeichnen.

## Eigene Begriffe je Instanz

Seit 26.10.2026 ersetzen Admins Texte unter Einstellungen → Begriffe. `t()` sucht in dieser
Reihenfolge: eigener Text der Sprache → Katalog der Sprache → eigener deutscher Text → deutscher
Katalog → Schlüssel. Ein eigener Text gilt nur, wenn es den Schlüssel gibt und seine Platzhalter
`{name}` dieselben sind (`{brand}` und `{oidc}` dürfen fehlen) — sonst still der Katalog, auch nach
einem Update. Gespeichert in `TermOverride` (Core), geladen von der Hülle beim Start, auch vor der
Anmeldung. Server-Meldungen (`tr()`) kennen die eigenen Begriffe noch nicht.

