<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { LOCALES, placeholders, t, type Locale } from '#core/i18n/i18n.svelte.ts';
  import { checkOwn, LOCALE_IDS, type TermEntry } from './terms';

  /**
   * Einen Text bearbeiten: je Sprache das Original und der eigene Text. Leer heisst „das Original“.
   * Ein eigener Text mit anderen Platzhaltern als das Original lässt sich nicht speichern - `t()`
   * nähme ihn ohnehin nicht (`validOverrides`).
   */
  interface Props {
    entry: TermEntry;
    busy?: boolean;
    onsave: (changes: Partial<Record<Locale, string | null>>) => void;
    oncancel: () => void;
  }

  let { entry, busy = false, onsave, oncancel }: Props = $props();

  // svelte-ignore state_referenced_locally
  let drafts = $state<Record<Locale, string>>({ de: entry.own.de ?? '', en: entry.own.en ?? '' });

  const languageName = (locale: Locale) => LOCALES.find((l) => l.id === locale)?.label ?? locale;
  const problem = (locale: Locale) => drafts[locale].trim() && checkOwn(entry.original[locale], drafts[locale]) === 'placeholders';
  let invalid = $derived(LOCALE_IDS.some(problem));
  let hasOwn = $derived(Object.keys(entry.own).length > 0);

  function changes(reset = false): Partial<Record<Locale, string | null>> {
    const result: Partial<Record<Locale, string | null>> = {};
    for (const locale of LOCALE_IDS) {
      const text = reset ? '' : drafts[locale].trim();
      result[locale] = text && text !== entry.original[locale] ? text : null;
    }
    return result;
  }
</script>

<Dialog open onOpenChange={(open) => !open && !busy && oncancel()}>
  <DialogContent class="sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{t('terms.edit.title')}</DialogTitle>
      <DialogDescription class="break-all font-mono text-xs">{entry.key}</DialogDescription>
    </DialogHeader>
    <form
      id="term-edit-form"
      class="space-y-4"
      onsubmit={(e) => {
        e.preventDefault();
        if (!invalid && !busy) onsave(changes());
      }}
    >
      {#each LOCALE_IDS as locale (locale)}
        {@const names = placeholders(entry.original[locale])}
        <div class="space-y-1.5">
          <Label for="term-own-{locale}">{t('terms.edit.own', { language: languageName(locale) })}</Label>
          <p class="break-words rounded-md border bg-muted/40 p-3 text-sm text-muted-foreground">
            <span class="sr-only">{t('terms.edit.original', { language: languageName(locale) })}:</span>
            {entry.original[locale]}
          </p>
          <Textarea
            id="term-own-{locale}"
            rows={2}
            bind:value={drafts[locale]}
            placeholder={entry.original[locale]}
            aria-invalid={problem(locale) || undefined}
          />
          {#if problem(locale)}
            <p class="text-sm text-destructive">{t('terms.edit.placeholders', { names: names.map((n) => `{${n}}`).join(' ') || '–' })}</p>
          {/if}
        </div>
      {/each}
    </form>
    <DialogFooter class="gap-2">
      {#if hasOwn}
        <Button variant="ghost" class="sm:mr-auto" onclick={() => onsave(changes(true))} disabled={busy}>{t('terms.edit.resetAll')}</Button>
      {/if}
      <Button variant="ghost" onclick={oncancel} disabled={busy}>{t('common.cancel')}</Button>
      <Button type="submit" form="term-edit-form" disabled={busy || invalid}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
