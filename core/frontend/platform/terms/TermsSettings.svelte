<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Download, RotateCcw, Search, Upload } from '@lucide/svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { LOCALES, catalogSnapshot, language, setTermOverrides, t, type Locale, type TermOverrides } from '#core/i18n/i18n.svelte.ts';
  import { loadTermOverrides, saveTermOverrides, type TermChanges } from '#core/api/terms.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import ReplaceDialog from './ReplaceDialog.svelte';
  import TermDialog from './TermDialog.svelte';
  import {
    SUGGESTED,
    buildEntries,
    changesFor,
    countWord,
    effective,
    parseTermsYaml,
    planReplace,
    searchEntries,
    toTermsYaml,
    type ReplacePlan,
    type TermEntry
  } from './terms';

  /**
   * Einstellungen → Begriffe (Core 1.3.4, nur Administratoren): Texte der Oberfläche für diese
   * Instanz überschreiben - „Anliegen“ heisst hier „Tickets“. Oben „Ersetzen in allen Texten“ mit
   * Vorschau, darunter jeder Text zum Suchen und Ändern, unten das Anpassungspaket (YAML).
   * Gespeichert wird sofort (`/api/i18n/overrides`), und `t()` zeigt es gleich (`setTermOverrides`).
   */

  const PAGE = 50;
  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';

  let overrides = $state<TermOverrides | null>(null);
  let error = $state('');
  let busy = $state(false);
  let query = $state('');
  let onlyOwn = $state(false);
  let shown = $state(PAGE);
  let editing = $state<TermEntry | null>(null);
  let fileInput = $state<HTMLInputElement | null>(null);

  let replaceLocale = $state<Locale>(language.locale);
  let from = $state('');
  let to = $state('');
  let plan = $state<ReplacePlan[] | null>(null);

  onMount(async () => {
    try {
      overrides = await loadTermOverrides();
    } catch (e) {
      error = (e as Error).message;
    }
  });

  /** Alle Texte des Core und der eingeschalteten Module, mit den eigenen. */
  let entries = $derived.by(() => {
    if (!overrides) return [];
    const { catalog, owners } = catalogSnapshot();
    return buildEntries(catalog, owners, overrides, (owner) => modules.isAvailable(owner));
  });
  let found = $derived(searchEntries(entries, query, onlyOwn));
  let suggestions = $derived(
    SUGGESTED[replaceLocale]
      .map((word) => ({ word, count: countWord(entries, replaceLocale, word) }))
      .filter((s) => s.count > 0)
  );

  $effect(() => {
    // Neue Suche: wieder oben anfangen.
    void query;
    void onlyOwn;
    shown = PAGE;
  });

  async function save(changes: TermChanges, done: string): Promise<boolean> {
    busy = true;
    try {
      overrides = await saveTermOverrides(changes);
      setTermOverrides(overrides);
      toast.success(done);
      return true;
    } catch (e) {
      toast.error(t('terms.notSaved'), { description: (e as Error).message });
      return false;
    } finally {
      busy = false;
    }
  }

  async function saveEntry(changes: Partial<Record<Locale, string | null>>) {
    if (!editing) return;
    const key = editing.key;
    const payload: TermChanges = {};
    for (const [locale, text] of Object.entries(changes) as [Locale, string | null][]) payload[locale] = { [key]: text };
    const reset = Object.values(changes).every((text) => text === null);
    if (await save(payload, t(reset ? 'terms.reset.done' : 'terms.saved'))) editing = null;
  }

  function resetEntry(entry: TermEntry) {
    const payload: TermChanges = {};
    for (const locale of Object.keys(entry.own) as Locale[]) payload[locale] = { [entry.key]: null };
    void save(payload, t('terms.reset.done'));
  }

  function preview(event: SubmitEvent) {
    event.preventDefault();
    const word = from.trim();
    if (!word) return;
    const steps = planReplace(entries, replaceLocale, word, to.trim());
    if (!steps.length) {
      toast.info(t('terms.replace.none', { word }));
      return;
    }
    plan = steps;
  }

  async function applyReplace(chosen: ReplacePlan[]) {
    const changes = changesFor(entries, replaceLocale, chosen);
    const count = chosen.length;
    const done = t(count === 1 ? 'terms.replace.done.one' : 'terms.replace.done.other', { count });
    if (await save({ [replaceLocale]: changes }, done)) {
      plan = null;
      from = '';
      to = '';
    }
  }

  function exportPackage() {
    const blob = new Blob([toTermsYaml(overrides ?? {})], { type: 'application/yaml' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `begriffe-${new Date().toISOString().slice(0, 10)}.yaml`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  async function importPackage(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    const result = parseTermsYaml(await file.text());
    if (!result.ok) {
      toast.error(t('terms.yaml.failed'), { description: t(result.key, result.params) });
      return;
    }
    await save(result.overrides, t('terms.yaml.done', { count: result.count }));
  }

  let ownCount = $derived(Object.values(overrides ?? {}).reduce((sum, texts) => sum + Object.keys(texts ?? {}).length, 0));
</script>

{#if error}
  <Alert variant="destructive"><AlertDescription>{t('terms.loadFailed', { error })}</AlertDescription></Alert>
{:else if !overrides}
  <div class="space-y-3"><Skeleton class="h-24 w-full" /><Skeleton class="h-64 w-full" /></div>
{:else}
  <div class="space-y-8">
    <SettingsSection title={t('terms.replace.title')} description={t('terms.replace.description')}>
      <form class="space-y-4" onsubmit={preview}>
        {#if suggestions.length}
          <div class="flex flex-wrap gap-2" role="group" aria-label={t('terms.replace.suggestions')}>
            {#each suggestions as suggestion (suggestion.word)}
              <Button
                type="button"
                size="sm"
                variant={from === suggestion.word ? 'secondary' : 'outline'}
                onclick={() => (from = suggestion.word)}
              >
                {t('terms.replace.suggestion', suggestion)}
              </Button>
            {/each}
          </div>
        {/if}
        <div class="grid gap-4 sm:grid-cols-[7rem_1fr_1fr_auto] sm:items-end">
          <div class="space-y-1.5">
            <Label for="terms-locale">{t('terms.replace.language')}</Label>
            <select id="terms-locale" class={selectClass} bind:value={replaceLocale}>
              {#each LOCALES as locale (locale.id)}<option value={locale.id}>{locale.label}</option>{/each}
            </select>
          </div>
          <div class="space-y-1.5">
            <Label for="terms-from">{t('terms.replace.from')}</Label>
            <Input id="terms-from" bind:value={from} autocomplete="off" />
          </div>
          <div class="space-y-1.5">
            <Label for="terms-to">{t('terms.replace.to')}</Label>
            <Input id="terms-to" bind:value={to} autocomplete="off" />
          </div>
          <Button type="submit" disabled={!from.trim() || busy}>{t('terms.replace.preview')}</Button>
        </div>
      </form>
    </SettingsSection>

    <SettingsSection title={t('terms.list.title')} description={t('terms.list.description')}>
      <div class="space-y-4">
        <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
          <div class="relative min-w-56 flex-1">
            <Search size={16} class="pointer-events-none absolute left-2.5 top-2.5 text-muted-foreground" />
            <Input class="pl-8" type="search" placeholder={t('terms.list.search')} aria-label={t('terms.list.search')} bind:value={query} />
          </div>
          <label class="flex items-center gap-2 text-sm">
            <Switch bind:checked={onlyOwn} disabled={!ownCount && !onlyOwn} />
            {t('terms.list.onlyOwn')}
          </label>
          <span class="text-sm text-muted-foreground">
            {t(found.length === 1 ? 'terms.list.count.one' : 'terms.list.count.other', { count: found.length })}
          </span>
        </div>
        {#if found.length === 0}
          <p class="text-sm text-muted-foreground">{t('terms.list.empty')}</p>
        {:else}
          <ul class="divide-y rounded-md border bg-muted/40">
            {#each found.slice(0, shown) as entry (entry.key)}
              {@const own = Object.keys(entry.own).length > 0}
              <li class="flex items-center gap-2 px-2 py-2">
                <button
                  type="button"
                  class="min-w-0 flex-1 text-left"
                  onclick={() => (editing = entry)}
                  aria-label={`${t('terms.list.edit')}: ${entry.key}`}
                >
                  <span class="flex items-center gap-2 text-sm">
                    <span class="min-w-0 truncate">{effective(entry, language.locale)}</span>
                    {#if own}
                      <Hint text={t('terms.list.own')}>
                        <span class="size-2 shrink-0 rounded-full bg-primary" role="img" aria-label={t('terms.list.own')}></span>
                      </Hint>
                    {/if}
                  </span>
                  <span class="block truncate font-mono text-xs text-muted-foreground">{entry.key}</span>
                </button>
                {#if own}
                  <Hint text={t('terms.list.reset')}>
                    <Button size="icon-sm" variant="ghost" onclick={() => resetEntry(entry)} disabled={busy} aria-label={t('terms.list.reset')}>
                      <RotateCcw />
                    </Button>
                  </Hint>
                {/if}
              </li>
            {/each}
          </ul>
          {#if found.length > shown}
            <Button size="sm" variant="outline" onclick={() => (shown += PAGE)}>{t('terms.list.more')}</Button>
          {/if}
        {/if}
      </div>
    </SettingsSection>

    <SettingsSection title={t('terms.yaml.title')} description={t('terms.yaml.description')}>
      <div class="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" onclick={exportPackage} disabled={!ownCount}><Download />{t('terms.yaml.export')}</Button>
        <Button size="sm" variant="outline" onclick={() => fileInput?.click()} disabled={busy}><Upload />{t('terms.yaml.import')}</Button>
        <input bind:this={fileInput} type="file" accept=".yaml,.yml,application/yaml,text/yaml" class="hidden" onchange={importPackage} />
      </div>
    </SettingsSection>
  </div>
{/if}

{#if editing}
  <TermDialog entry={editing} {busy} onsave={saveEntry} oncancel={() => (editing = null)} />
{/if}

{#if plan}
  <ReplaceDialog from={from.trim()} to={to.trim()} {plan} {busy} onapply={applyReplace} oncancel={() => (plan = null)} />
{/if}
