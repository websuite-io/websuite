<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { KeyRound, Plus, RefreshCw, Trash2 } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import {
    loadDoctypes,
    loadTriggerSettings,
    loadTriggerStatus,
    renewSecret,
    saveTriggers,
    syncTriggers,
    type FrappeOption,
    type FrappeTrigger,
    type FrappeTriggerSettings
  } from './api';

  /**
   * Frappe als Auslöser (Platz `automationen.settings`): welche DocTypes und Ereignisse als
   * Webhook aus Frappe ankommen. Hinzufügen und Entfernen legen die Webhooks drüben gleich an bzw.
   * löschen sie (frische Anmeldung - sie tragen unser Geheimnis). Der Punkt je Auslöser zeigt, was
   * in Frappe wirklich steht.
   */
  const SELECT = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';

  let settings = $state<FrappeTriggerSettings | null>(null);
  let present = $state<Record<string, boolean> | null>(null);
  let doctypes = $state<FrappeOption[]>([]);
  let doctype = $state('');
  let event = $state('after_insert');
  let busy = $state(false);

  onMount(async () => {
    try {
      settings = await loadTriggerSettings();
    } catch (e) {
      toast.error((e as Error).message);
      return;
    }
    if (!settings.configured) return;
    refreshStatus();
    doctypes = await loadDoctypes().catch(() => []);
  });

  function refreshStatus() {
    loadTriggerStatus()
      .then((status) => (present = status.ok ? status.webhooks : null))
      .catch(() => (present = null));
  }

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');
  const eventLabel = (name: string) => t(`automationen.frappe.event.${name}`);

  function stateOf(trigger: FrappeTrigger): { text: string; dot: string } {
    if (trigger.state === 'error') return { text: t('automationen.frappe.settings.failed', { error: trigger.error }), dot: 'bg-destructive' };
    const there = present?.[`${trigger.doctype}|${trigger.event}`];
    if (present && there === undefined) return { text: t('automationen.frappe.state.missing'), dot: 'bg-warning' };
    if (there === false) return { text: t('automationen.frappe.state.off'), dot: 'bg-muted-foreground/40' };
    return { text: t('automationen.frappe.state.ok'), dot: 'bg-success' };
  }

  async function run(action: () => Promise<FrappeTriggerSettings>, done: string) {
    busy = true;
    try {
      settings = await action();
      const failed = settings.triggers.find((trigger) => trigger.state === 'error');
      if (failed) toast.error(t('automationen.frappe.settings.failed', { error: failed.error }));
      else toast.success(t(done));
      refreshStatus();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  const pairs = () => (settings?.triggers ?? []).map(({ doctype, event }) => ({ doctype, event }));

  async function add() {
    const name = doctype.trim();
    if (!name) return;
    await run(() => saveTriggers([...pairs(), { doctype: name, event }]), 'automationen.frappe.settings.added');
    doctype = '';
  }

  async function remove(trigger: FrappeTrigger) {
    await run(
      () => saveTriggers(pairs().filter((p) => p.doctype !== trigger.doctype || p.event !== trigger.event)),
      'automationen.frappe.settings.removed'
    );
  }

  async function renew() {
    const ok = await confirmAction({
      title: t('automationen.frappe.settings.renew.title'),
      description: t('automationen.frappe.settings.renew.description'),
      confirmLabel: t('automationen.frappe.settings.renew')
    });
    if (ok) await run(renewSecret, 'automationen.frappe.settings.renewed');
  }
</script>

<SettingsSection title={t('automationen.frappe.settings.title')} description={t('automationen.frappe.settings.hint')}>
  {#if !settings}
    <Skeleton class="h-24 w-full" />
  {:else if !settings.configured}
    <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border border-dashed bg-card p-3">
      <p class="text-sm text-muted-foreground">{t('automationen.frappe.settings.notConfigured')}</p>
      <Button variant="outline" size="sm" href="/frappe/einstellungen">{t('automationen.frappe.settings.setup')}</Button>
    </div>
  {:else}
    <div class="space-y-4">
      {#if settings.triggers.length}
        <ul class="divide-y rounded-md border">
          {#each settings.triggers as trigger (`${trigger.doctype}|${trigger.event}`)}
            {@const look = stateOf(trigger)}
            <li class="flex items-center justify-between gap-2 p-3 text-sm">
              <div class="flex min-w-0 items-center gap-2">
                <Hint text={look.text}>
                  <span class="inline-block size-2 shrink-0 rounded-full {look.dot}" role="img" aria-label={look.text}></span>
                </Hint>
                <Hint text={t('automationen.frappe.settings.eventName', { name: trigger.event_name })}>
                  <span class="truncate">{trigger.doctype} · {eventLabel(trigger.event)}</span>
                </Hint>
              </div>
              <Hint text={t('automationen.frappe.settings.remove')}>
                <Button variant="ghost" size="icon" disabled={busy} aria-label={t('automationen.frappe.settings.remove')} onclick={() => remove(trigger)}>
                  <Trash2 size={16} />
                </Button>
              </Hint>
            </li>
          {/each}
        </ul>
      {:else}
        <div class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('automationen.frappe.settings.empty')}</div>
      {/if}

      <div class="flex flex-wrap items-end gap-2">
        <div class="min-w-48 flex-1 space-y-1.5">
          <Label for="frappe-trigger-doctype">{t('automationen.frappe.settings.doctype')}</Label>
          <Input id="frappe-trigger-doctype" list="frappe-trigger-doctypes" bind:value={doctype} placeholder="Sales Invoice" />
          <datalist id="frappe-trigger-doctypes">
            {#each doctypes as option (option.value)}<option value={option.value}>{option.detail}</option>{/each}
          </datalist>
        </div>
        <div class="w-40 space-y-1.5">
          <Label for="frappe-trigger-event">{t('automationen.frappe.settings.event')}</Label>
          <select id="frappe-trigger-event" class={SELECT} bind:value={event}>
            {#each settings.events as name (name)}<option value={name}>{eventLabel(name)}</option>{/each}
          </select>
        </div>
        <Button disabled={busy || !doctype.trim()} onclick={add}>
          <Plus size={16} class="mr-1" />{t('automationen.frappe.settings.add')}
        </Button>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" disabled={busy} onclick={() => run(syncTriggers, 'automationen.frappe.settings.synced')}>
          <RefreshCw size={16} class="mr-1" />{t('automationen.frappe.settings.sync')}
        </Button>
        <Button variant="ghost" size="sm" disabled={busy} onclick={renew}>
          <KeyRound size={16} class="mr-1" />{t('automationen.frappe.settings.renew')}
        </Button>
        {#if settings.synced_at}
          <span class="text-xs text-muted-foreground">{t('automationen.frappe.settings.syncedAt', { when: when(settings.synced_at) })}</span>
        {/if}
      </div>
    </div>
  {/if}
</SettingsSection>
