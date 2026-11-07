<script lang="ts">
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LICENSE_TEXTS, LICENSE_TEXT_LABELS, type LicenseText } from './summary';
  import { loadLicenseText } from './texts';

  /**
   * Die Lizenz in ganz gross: am Handy der ganze Schirm, sonst ein breiter
   * Dialog. Oben die Wahl zwischen AGPL, Zusätzen und Urhebervermerk.
   */
  let { open = $bindable(false), initial = 'agpl' }: { open?: boolean; initial?: LicenseText } =
    $props();

  // svelte-ignore state_referenced_locally
  let which = $state<LicenseText>(initial);
  let text = $state('');
  let error = $state('');

  $effect(() => {
    if (open) which = initial;
  });

  $effect(() => {
    if (!open) return;
    const current = which;
    text = '';
    error = '';
    loadLicenseText(current).then(
      (loaded) => {
        if (current === which) text = loaded;
      },
      (e) => (error = e instanceof Error ? e.message : String(e))
    );
  });

</script>

<Dialog.Root bind:open>
  <Dialog.Content
    class="flex h-[100dvh] max-h-[100dvh] w-full max-w-full flex-col gap-4 rounded-none p-4 sm:h-[85vh] sm:max-w-3xl sm:rounded-xl sm:p-6"
  >
    <Dialog.Header>
      <Dialog.Title class="text-lg font-semibold tracking-tight">{t('license.title')}</Dialog.Title>
    </Dialog.Header>

    <div class="relative flex flex-wrap gap-2" role="tablist">
      <SelectionPill />
      {#each LICENSE_TEXTS as option (option)}
        {@const chosen = which === option}
        <button
          type="button"
          role="tab"
          aria-selected={chosen}
          class="relative rounded-full px-3 py-1.5 text-sm transition-colors {chosen
            ? 'font-medium text-foreground'
            : 'text-muted-foreground hover:text-foreground'}"
          onclick={() => (which = option)}
        >
          {t(LICENSE_TEXT_LABELS[option])}
        </button>
      {/each}
    </div>

    <ScrollArea class="min-h-0 flex-1 rounded-md border bg-muted/40">
      {#if error}
        <p class="p-3 text-sm text-destructive">{error}</p>
      {:else}
        <pre class="p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap sm:text-sm">{text || t('common.loading')}</pre>
      {/if}
    </ScrollArea>
  </Dialog.Content>
</Dialog.Root>
