<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { RotateCw } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadDeliveries, resendDelivery, type ModuleEvent, type Webhook, type WebhookDelivery } from './api.ts';

  /** Die letzten Zustellungen eines Webhooks - Stand als Punkt, Inhalt aufklappbar, erneut senden. */
  let {
    open = $bindable(false),
    webhook,
    events
  }: { open?: boolean; webhook: Webhook | null; events: ModuleEvent[] } = $props();

  let deliveries = $state<WebhookDelivery[] | null>(null);
  let error = $state('');

  $effect(() => {
    if (!open || !webhook) return;
    deliveries = null;
    error = '';
    loadDeliveries(webhook.id)
      .then((data) => (deliveries = data.deliveries))
      .catch((e) => (error = (e as Error).message));
  });

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');

  function eventLabel(name: string) {
    if (name === 'core.webhook.test') return t('core.webhooks.testEvent');
    const found = events.find((event) => event.name === name);
    return found ? t(found.label) : name;
  }

  function stateText(delivery: WebhookDelivery) {
    const base =
      delivery.state === 'pending'
        ? t('core.webhooks.delivery.pending', { when: when(delivery.next_attempt_at) })
        : t(`core.webhooks.delivery.${delivery.state}`);
    const detail = [delivery.last_status, delivery.last_error].filter(Boolean).join(' · ');
    return [base, t('core.webhooks.delivery.attempts', { count: delivery.attempts }), detail].filter(Boolean).join(' – ');
  }

  const dot = (state: WebhookDelivery['state']) =>
    state === 'done' ? 'bg-success' : state === 'failed' ? 'bg-destructive' : 'bg-warning';

  async function resend(delivery: WebhookDelivery) {
    try {
      const fresh = await resendDelivery(delivery.id);
      deliveries = [fresh, ...(deliveries ?? [])];
      toast.success(t('core.webhooks.resent'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-2xl">
    <DialogHeader>
      <DialogTitle>{t('core.webhooks.deliveries')} · {webhook?.label ?? ''}</DialogTitle>
    </DialogHeader>
    {#if error}
      <p class="text-sm text-destructive">{error}</p>
    {:else if !deliveries}
      <Skeleton class="h-24 w-full" />
    {:else if !deliveries.length}
      <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('core.webhooks.deliveries.empty')}</p>
    {:else}
      <ul class="max-h-[60vh] divide-y overflow-y-auto rounded-md border">
        {#each deliveries as delivery (delivery.id)}
          <li class="space-y-2 p-3 text-sm">
            <div class="flex items-center justify-between gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <Hint text={stateText(delivery)}>
                  <span class="inline-block size-2 shrink-0 rounded-full {dot(delivery.state)}" role="img" aria-label={stateText(delivery)}></span>
                </Hint>
                <span class="truncate font-medium">{eventLabel(delivery.event)}</span>
                <span class="shrink-0 text-xs text-muted-foreground">{when(delivery.created_at)}</span>
              </div>
              {#if delivery.state !== 'pending'}
                <Hint text={t('core.webhooks.resend')}>
                  <Button variant="ghost" size="icon" aria-label={t('core.webhooks.resend')} onclick={() => resend(delivery)}>
                    <RotateCw size={16} />
                  </Button>
                </Hint>
              {/if}
            </div>
            <details>
              <summary class="cursor-pointer text-xs text-muted-foreground">JSON</summary>
              <pre class="mt-2 overflow-x-auto rounded-md border bg-muted/40 p-3 font-mono text-xs">{JSON.stringify(delivery.payload, null, 2)}</pre>
            </details>
          </li>
        {/each}
      </ul>
    {/if}
  </DialogContent>
</Dialog>
