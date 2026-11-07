<script lang="ts">
  import { toast } from 'svelte-sonner';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { desktopState } from '../lib/desktopState.svelte';
  import { SHORTCUTS } from '../lib/shortcuts';

  /**
   * Die Übersicht der Tastenkürzel (Desktop 0.4) - mit `?`, aus der Fensterliste oder der Hilfe.
   * Hier werden sie auch abgeschaltet, für das Konto auf jedem Gerät.
   */

  const viewer = $derived(modules.all.find((m) => m.docsViewer));
  const hilfe = $derived(viewer ? `${viewer.href}?seite=${encodeURIComponent('module/desktop/hilfe/#tastenkürzel')}` : null);

  /** Der Fokus beginnt am Schalter - nicht am Tooltip daneben, der sonst gleich aufginge. */
  let schalter = $state<HTMLButtonElement | null>(null);

  async function umschalten(on: boolean) {
    if (!(await desktopState.setShortcuts(on))) toast.error(t('desktop.shortcuts.saveFailed'));
  }
</script>

<Dialog.Root bind:open={desktopState.overviewOpen}>
  <Dialog.Content
    class="sm:max-w-md"
    onOpenAutoFocus={(event) => {
      event.preventDefault();
      schalter?.focus();
    }}
  >
    <Dialog.Header>
      <Dialog.Title>{t('desktop.shortcuts.title')}</Dialog.Title>
      <Dialog.Description>{t('desktop.shortcuts.description')}</Dialog.Description>
    </Dialog.Header>

    <div class="space-y-4">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-1.5">
          <Label for="desktop-shortcuts">{t('desktop.shortcuts.enabled')}</Label>
          <InfoHint text={t('desktop.shortcuts.enabledHint')} />
        </div>
        <Switch bind:ref={schalter} id="desktop-shortcuts" checked={desktopState.shortcuts} onCheckedChange={umschalten} />
      </div>

      <dl class="divide-y rounded-md border bg-muted/40 text-sm {desktopState.shortcuts ? '' : 'opacity-60'}">
        {#each SHORTCUTS as kuerzel (kuerzel.action)}
          <div class="flex items-center justify-between gap-3 px-3 py-2">
            <dt>{t(`desktop.shortcuts.${kuerzel.action}`)}</dt>
            <dd class="flex shrink-0 items-center gap-1">
              {#if kuerzel.chord}
                <kbd class="bg-card rounded border px-1.5 py-0.5 font-mono text-xs">{t('desktop.shortcuts.modifier')}</kbd>
              {/if}
              <kbd class="bg-card rounded border px-1.5 py-0.5 font-mono text-xs">{kuerzel.key}</kbd>
            </dd>
          </div>
        {/each}
        <div class="flex items-center justify-between gap-3 px-3 py-2">
          <dt>{t('desktop.shortcuts.escape')}</dt>
          <dd><kbd class="bg-card rounded border px-1.5 py-0.5 font-mono text-xs">Esc</kbd></dd>
        </div>
      </dl>

      {#if hilfe}
        <a href={hilfe} class="text-primary text-sm underline-offset-4 hover:underline" onclick={() => (desktopState.overviewOpen = false)}>
          {t('desktop.shortcuts.help')}
        </a>
      {/if}
    </div>
  </Dialog.Content>
</Dialog.Root>
