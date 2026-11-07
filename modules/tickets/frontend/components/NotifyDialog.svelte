<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadNotifySettings, saveNotifySettings, type NotifySettings } from '../lib/api';

  /**
   * Welche Meldungen der Glocke das eigene Konto zu Tickets bekommt (Ticket 0.6) und ob es abwesend ist
   * (0.7, reihum keine neuen Tickets) - gespeichert beim Umschalten.
   */
  let { open = $bindable(false) }: { open?: boolean } = $props();

  let settings = $state<NotifySettings | null>(null);
  const KINDS = ['assigned', 'reply', 'due'] as const;

  $effect(() => {
    if (open) void loadNotifySettings().then((s) => (settings = s)).catch((e) => toast.error((e as Error).message));
  });

  async function toggle(kind: (typeof KINDS)[number] | 'away', on: boolean) {
    try {
      settings = await saveNotifySettings({ [kind]: on });
      toast.success(t('tickets.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('tickets.notify.title')}</DialogTitle>
    </DialogHeader>
    {#if settings}
      <div class="space-y-4">
        {#each KINDS as kind (kind)}
          <div class="flex items-center justify-between gap-2">
            <Label for="notify-{kind}" class="inline-flex items-center gap-1.5">{t(`tickets.notify.setting.${kind}`)}<InfoHint text={t(`tickets.notify.setting.${kind}.hint`)} /></Label>
            <Switch id="notify-{kind}" checked={settings[kind]} onCheckedChange={(on: boolean) => toggle(kind, on)} />
          </div>
        {/each}
        <!-- Ticket 0.7: abwesend - reihum bekommt man keine neuen Tickets. -->
        <div class="flex items-center justify-between gap-2 border-t pt-4">
          <Label for="notify-away" class="inline-flex items-center gap-1.5">{t('tickets.notify.setting.away')}<InfoHint text={t('tickets.notify.setting.away.hint')} /></Label>
          <Switch id="notify-away" checked={!!settings.away} onCheckedChange={(on: boolean) => toggle('away', on)} />
        </div>
      </div>
    {/if}
  </DialogContent>
</Dialog>
