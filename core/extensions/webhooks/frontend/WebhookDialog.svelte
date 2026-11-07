<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import {
    createWebhook,
    updateWebhook,
    type ModuleEvent,
    type Webhook,
    type WebhookDraft,
    type WebhooksOverview
  } from './api.ts';

  /** Einen Webhook anlegen oder bearbeiten: Name, Adresse, welche Ereignisse. */
  let {
    open = $bindable(false),
    events,
    webhook = null,
    onsaved
  }: {
    open?: boolean;
    events: ModuleEvent[];
    /** Bearbeiten; ohne: anlegen. */
    webhook?: Webhook | null;
    onsaved: (overview: WebhooksOverview) => void;
  } = $props();

  let draft = $state<WebhookDraft>({ label: '', url: '', events: [] });
  let busy = $state(false);

  $effect(() => {
    if (!open) return;
    draft = webhook
      ? { label: webhook.label, url: webhook.url, events: [...webhook.events] }
      : { label: '', url: '', events: [] };
  });

  /** Die Ereignisse nach Modul - in der Reihenfolge, in der sie angemeldet sind. */
  let groups = $derived(
    events.reduce<{ module: string; items: ModuleEvent[] }[]>((out, event) => {
      const group = out.find((entry) => entry.module === event.module);
      if (group) group.items.push(event);
      else out.push({ module: event.module, items: [event] });
      return out;
    }, [])
  );

  function toggle(name: string, on: boolean) {
    draft.events = on ? [...draft.events, name] : draft.events.filter((entry) => entry !== name);
  }

  async function save() {
    busy = true;
    try {
      const overview = webhook ? await updateWebhook(webhook.id, draft) : await createWebhook(draft);
      toast.success(t('core.webhooks.saved'));
      open = false;
      onsaved(overview);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{webhook ? t('core.webhooks.edit') : t('core.webhooks.add')}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label for="webhook-label">{t('core.webhooks.label')}</Label>
        <Input id="webhook-label" bind:value={draft.label} placeholder="n8n" />
      </div>
      <div class="space-y-1.5">
        <Label for="webhook-url">{t('core.webhooks.url')}</Label>
        <Input id="webhook-url" type="url" autocomplete="off" bind:value={draft.url} placeholder="https://" />
      </div>
      <div class="space-y-1.5">
        <p class="text-sm font-medium">{t('core.webhooks.events')}</p>
        {#if groups.length}
          <div class="max-h-64 space-y-3 overflow-y-auto rounded-md border bg-muted/40 p-3">
            {#each groups as group (group.module)}
              <div class="space-y-1.5">
                <p class="text-xs text-muted-foreground">{modules.find(group.module)?.label ?? group.module}</p>
                {#each group.items as event (event.name)}
                  <label class="flex items-center gap-2 text-sm">
                    <Checkbox
                      checked={draft.events.includes(event.name)}
                      onCheckedChange={(on) => toggle(event.name, on === true)}
                    />
                    <span class="min-w-0 truncate">{t(event.label)}</span>
                  </label>
                {/each}
              </div>
            {/each}
          </div>
        {:else}
          <p class="text-sm text-muted-foreground">{t('core.webhooks.noEvents')}</p>
        {/if}
      </div>
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button disabled={busy || !draft.url.trim() || !draft.events.length} onclick={save}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
