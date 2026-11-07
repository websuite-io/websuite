<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { History, KeyRound, Pencil, Plus, Send, Trash2 } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import {
    deleteWebhook,
    loadWebhooks,
    renewSecret,
    sendTest,
    updateWebhook,
    type Webhook,
    type WebhooksOverview
  } from './api.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import DeliveriesDialog from './DeliveriesDialog.svelte';
  import WebhookDialog from './WebhookDialog.svelte';

  /**
   * Einstellungen → Verbindungen → Webhooks (Erweiterung `core.webhooks`, Platz
   * `core.settings.webhooks`): welche Ereignisse der Module an welche Adresse gehen. Nur für
   * Administratoren. Ein Webhook, den ein Modul angelegt
   * hat (Automationen), lässt sich hier nur ein- und ausschalten.
   */

  let data = $state<WebhooksOverview | null>(null);
  let error = $state('');
  let editOpen = $state(false);
  let editing = $state<Webhook | null>(null);
  let historyOpen = $state(false);
  let showing = $state<Webhook | null>(null);
  let secret = $state<{ label: string; value: string } | null>(null);
  let busy = $state('');

  onMount(async () => {
    try {
      data = await loadWebhooks();
    } catch (e) {
      error = (e as Error).message;
    }
  });

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');

  function stateText(hook: Webhook) {
    if (!hook.enabled) return hook.disabled_reason || t('core.webhooks.state.off');
    if (hook.last_delivery_ok === null) return t('core.webhooks.state.never');
    return t(hook.last_delivery_ok ? 'core.webhooks.state.ok' : 'core.webhooks.state.failed', { when: when(hook.last_delivery_at) });
  }

  const dot = (hook: Webhook) =>
    !hook.enabled || hook.last_delivery_ok === null
      ? 'bg-muted-foreground/40'
      : hook.last_delivery_ok
        ? 'bg-success'
        : 'bg-destructive';

  function saved(overview: WebhooksOverview) {
    data = overview;
    if (overview.created?.secret) secret = { label: overview.created.label, value: overview.created.secret };
  }

  async function toggle(hook: Webhook, enabled: boolean) {
    try {
      data = await updateWebhook(hook.id, { enabled });
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function test(hook: Webhook) {
    busy = hook.id;
    try {
      const result = await sendTest(hook.id);
      if (result.state === 'done') toast.success(t('core.webhooks.test.ok'));
      else toast.error(t('core.webhooks.test.failed', { detail: result.last_error || String(result.last_status ?? '') }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  async function renew(hook: Webhook) {
    try {
      const fresh = await renewSecret(hook.id);
      secret = { label: fresh.label, value: fresh.secret ?? '' };
      toast.success(t('core.webhooks.secret.renewed'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove(hook: Webhook) {
    const ok = await confirmAction({
      title: t('core.webhooks.delete.title'),
      description: t('core.webhooks.delete.description'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      data = await deleteWebhook(hook.id);
      toast.success(t('core.webhooks.deleted'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      toast.error(t('api.copyFailed'));
    }
  }
</script>

<SettingsSection title={t('core.webhooks.title')} description={t('core.webhooks.hint')}>
  {#if error}
    <p class="text-sm text-destructive">{error}</p>
  {:else if !data}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      {#if data.webhooks.length}
        <ul class="divide-y rounded-md border">
          {#each data.webhooks as hook (hook.id)}
            <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
              <div class="flex min-w-0 items-center gap-2">
                <Hint text={stateText(hook)}>
                  <span class="inline-block size-2 shrink-0 rounded-full {dot(hook)}" role="img" aria-label={stateText(hook)}></span>
                </Hint>
                <div class="min-w-0">
                  <p class="truncate font-medium">{hook.label}</p>
                  <p class="truncate text-xs text-muted-foreground">
                    {hook.url}{#if hook.module} · {t('core.webhooks.byModule', { module: modules.find(hook.module)?.label ?? hook.module })}{/if}{#if hook.pending}
                      · {t('core.webhooks.pending', { count: hook.pending })}{/if}
                  </p>
                </div>
              </div>
              <div class="flex items-center gap-2">
                <Hint text={t('core.webhooks.enabled')}>
                  <Switch checked={hook.enabled} onCheckedChange={(on) => toggle(hook, on)} aria-label={t('core.webhooks.enabled')} />
                </Hint>
                <Hint text={t('core.webhooks.test')}>
                  <Button variant="ghost" size="icon" disabled={busy === hook.id} aria-label={t('core.webhooks.test')} onclick={() => test(hook)}>
                    <Send size={16} />
                  </Button>
                </Hint>
                <Hint text={t('core.webhooks.deliveries')}>
                  <Button variant="ghost" size="icon" aria-label={t('core.webhooks.deliveries')} onclick={() => { showing = hook; historyOpen = true; }}>
                    <History size={16} />
                  </Button>
                </Hint>
                {#if !hook.module}
                  <Hint text={t('core.webhooks.secret.renew')}>
                    <Button variant="ghost" size="icon" aria-label={t('core.webhooks.secret.renew')} onclick={() => renew(hook)}>
                      <KeyRound size={16} />
                    </Button>
                  </Hint>
                  <Hint text={t('core.webhooks.edit')}>
                    <Button variant="ghost" size="icon" aria-label={t('core.webhooks.edit')} onclick={() => { editing = hook; editOpen = true; }}>
                      <Pencil size={16} />
                    </Button>
                  </Hint>
                  <Hint text={t('common.delete')}>
                    <Button variant="ghost" size="icon" aria-label={t('common.delete')} onclick={() => remove(hook)}><Trash2 size={16} /></Button>
                  </Hint>
                {/if}
              </div>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('core.webhooks.empty')}</p>
      {/if}
      <Button variant="outline" disabled={!data.events.length} onclick={() => { editing = null; editOpen = true; }}>
        <Plus size={16} class="mr-1" />{t('core.webhooks.add')}
      </Button>
    </div>
  {/if}
</SettingsSection>

{#if data}
  <WebhookDialog bind:open={editOpen} events={data.events} webhook={editing} onsaved={saved} />
  <DeliveriesDialog bind:open={historyOpen} webhook={showing} events={data.events} />
{/if}

<Dialog open={secret !== null} onOpenChange={(open) => { if (!open) secret = null; }}>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('core.webhooks.secret.title')} · {secret?.label ?? ''}</DialogTitle>
    </DialogHeader>
    <div class="space-y-1.5">
      <p class="text-sm text-muted-foreground">{t('core.webhooks.secret.hint')}</p>
      <div class="flex items-stretch gap-2">
        <code class="min-w-0 flex-1 overflow-x-auto rounded-md border bg-muted/40 px-3 py-2 font-mono text-xs whitespace-nowrap">{secret?.value}</code>
        <Button variant="outline" size="sm" class="h-auto px-2.5" onclick={() => secret && copy(secret.value)}>{t('api.copy')}</Button>
      </div>
    </div>
  </DialogContent>
</Dialog>
