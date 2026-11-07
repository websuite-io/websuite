<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadNotifySettings, saveNotifySettings } from '../lib/api';
  import type { NotifySettings } from '../types';

  /** Welche Meldungen der Glocke das eigene Konto zu Aufgaben bekommt (Projekt 0.9) - gespeichert beim Umschalten. */
  let { open = $bindable(false) }: { open?: boolean } = $props();

  let settings = $state<NotifySettings | null>(null);
  const KINDS = ['assigned', 'commented', 'due'] as const;

  $effect(() => {
    if (open) void loadNotifySettings().then((s) => (settings = s)).catch((e) => toast.error((e as Error).message));
  });

  async function toggle(kind: (typeof KINDS)[number], on: boolean) {
    try {
      settings = await saveNotifySettings({ [kind]: on });
      toast.success(t('projekte.notify.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('projekte.notify.title')}</DialogTitle>
    </DialogHeader>
    {#if settings}
      <div class="space-y-4">
        {#each KINDS as kind (kind)}
          <div class="flex items-center justify-between gap-2">
            <Label for="projekte-notify-{kind}" class="inline-flex items-center gap-1.5">{t(`projekte.notify.setting.${kind}`)}<InfoHint text={t(`projekte.notify.setting.${kind}.hint`)} /></Label>
            <Switch id="projekte-notify-{kind}" checked={settings[kind]} onCheckedChange={(on: boolean) => toggle(kind, on)} />
          </div>
        {/each}
      </div>
    {/if}
  </DialogContent>
</Dialog>
