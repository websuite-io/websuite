<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Plus, X } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ModuleEvent } from '#core/api/events.ts';
  import {
    createRule,
    emptyRule,
    updateRule,
    type Rule,
    type RuleArgument,
    type RuleDraft,
    type RuleOp,
    type RulesOverview,
    type RuleTool
  } from '../lib/rules';
  import ToolArgumentField from './ToolArgumentField.svelte';

  /**
   * Eine Regel anlegen oder bearbeiten: Wenn (Ereignis oder Zeitplan), falls (Bedingungen),
   * dann (Mail, Webhook, Werkzeug). Platzhalter `{feld}` kommen aus dem Beispiel des Ereignisses.
   */
  let {
    open = $bindable(false),
    rule = null,
    events,
    tools,
    onsaved
  }: {
    open?: boolean;
    rule?: Rule | null;
    events: ModuleEvent[];
    tools: RuleTool[];
    onsaved: (overview: RulesOverview) => void;
  } = $props();

  const OPS: RuleOp[] = ['eq', 'neq', 'contains', 'empty', 'not_empty'];
  const DAYS = [0, 1, 2, 3, 4, 5, 6];
  const SELECT = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';

  let draft = $state<RuleDraft>(emptyRule());
  let busy = $state(false);

  $effect(() => {
    if (!open) return;
    // Eine Kopie, kein Verweis: `rule` ist reaktiver Zustand der Liste (`structuredClone` scheitert daran).
    const from = rule ? $state.snapshot(rule) : null;
    draft = from
      ? {
          name: from.name, enabled: from.enabled, trigger: from.trigger, event: from.event, time: from.time || '08:00',
          weekdays: from.weekdays.length ? from.weekdays : [0, 1, 2, 3, 4], conditions: from.conditions,
          action: from.action, config: from.config
        }
      : { ...emptyRule(), event: events[0]?.name ?? '' };
  });

  let triggerValue = $derived(draft.trigger === 'schedule' ? '__schedule' : draft.event);
  let event = $derived(events.find((e) => e.name === draft.event));
  /** Felder, die das Ereignis mitbringt - für Bedingungen und Platzhalter. */
  let fields = $derived(draft.trigger === 'schedule' ? ['date', 'time'] : Object.keys(event?.example ?? {}));
  let placeholders = $derived(fields.map((field) => `{${field}}`).join(' '));
  let tool = $derived(tools.find((entry) => entry.name === draft.config.tool));
  let toolFields = $derived(Object.entries(tool?.input_schema.properties ?? {}));

  function chooseTrigger(value: string) {
    if (value === '__schedule') {
      draft.trigger = 'schedule';
      draft.conditions = [];
    } else {
      draft.trigger = 'event';
      draft.event = value;
    }
  }

  function chooseAction(value: string) {
    draft.action = value as RuleDraft['action'];
    draft.config =
      value === 'email'
        ? { to: '', subject: '', text: '' }
        : value === 'webhook'
          ? { url: '' }
          : { tool: tools[0]?.name ?? '', arguments: {} };
  }

  function toggleDay(day: number) {
    draft.weekdays = draft.weekdays.includes(day)
      ? draft.weekdays.filter((d) => d !== day)
      : [...draft.weekdays, day].sort();
  }

  function setArgument(name: string, value: RuleArgument) {
    draft.config = { ...draft.config, arguments: { ...(draft.config.arguments ?? {}), [name]: value } };
  }

  async function save() {
    busy = true;
    try {
      const overview = rule ? await updateRule(rule.id, draft) : await createRule(draft);
      toast.success(t('automationen.rules.saved'));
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
  <DialogContent class="max-h-[90vh] overflow-y-auto sm:max-w-xl">
    <DialogHeader>
      <DialogTitle>{rule ? t('automationen.rules.edit') : t('automationen.rules.add')}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label for="rule-name">{t('automationen.rules.name')}</Label>
        <Input id="rule-name" bind:value={draft.name} />
      </div>

      <div class="space-y-1.5">
        <Label for="rule-trigger">{t('automationen.rules.when')}</Label>
        <select id="rule-trigger" class={SELECT} value={triggerValue} onchange={(e) => chooseTrigger(e.currentTarget.value)}>
          {#each events as option (option.name)}<option value={option.name}>{t(option.label)}</option>{/each}
          <option value="__schedule">{t('automationen.rules.schedule')}</option>
        </select>
      </div>

      {#if draft.trigger === 'schedule'}
        <div class="flex flex-wrap items-end gap-2">
          <div class="space-y-1.5">
            <Label for="rule-time">{t('automationen.rules.time')}</Label>
            <Input id="rule-time" type="time" class="w-32" bind:value={draft.time} />
          </div>
          <div class="flex flex-wrap gap-1" role="group" aria-label={t('automationen.rules.days')}>
            {#each DAYS as day (day)}
              <Button
                size="sm"
                variant={draft.weekdays.includes(day) ? 'secondary' : 'ghost'}
                aria-pressed={draft.weekdays.includes(day)}
                onclick={() => toggleDay(day)}
              >
                {t(`automationen.rules.day.${day}`)}
              </Button>
            {/each}
          </div>
        </div>
      {:else}
        <div class="space-y-1.5">
          <div class="flex items-center gap-1.5">
            <p class="text-sm font-medium">{t('automationen.rules.if')}</p>
            <InfoHint text={t('automationen.rules.ifHint')} />
          </div>
          {#each draft.conditions as condition, index (index)}
            <div class="flex items-center gap-2">
              <select class={SELECT} bind:value={condition.field} aria-label={t('automationen.rules.field')}>
                {#each fields as field (field)}<option value={field}>{field}</option>{/each}
              </select>
              <select class={SELECT} bind:value={condition.op} aria-label={t('automationen.rules.op')}>
                {#each OPS as op (op)}<option value={op}>{t(`automationen.rules.op.${op}`)}</option>{/each}
              </select>
              {#if condition.op !== 'empty' && condition.op !== 'not_empty'}
                <Input bind:value={condition.value} aria-label={t('automationen.rules.value')} />
              {/if}
              <Hint text={t('common.delete')}>
                <Button variant="ghost" size="icon" aria-label={t('common.delete')} onclick={() => (draft.conditions = draft.conditions.filter((_, i) => i !== index))}>
                  <X size={16} />
                </Button>
              </Hint>
            </div>
          {/each}
          <Button variant="ghost" size="sm" disabled={!fields.length} onclick={() => (draft.conditions = [...draft.conditions, { field: fields[0] ?? '', op: 'eq', value: '' }])}>
            <Plus size={16} class="mr-1" />{t('automationen.rules.addCondition')}
          </Button>
        </div>
      {/if}

      <div class="space-y-1.5">
        <div class="flex items-center gap-1.5">
          <Label for="rule-action">{t('automationen.rules.then')}</Label>
          <InfoHint text={t('automationen.rules.placeholders', { list: placeholders || '–' })} />
        </div>
        <select id="rule-action" class={SELECT} value={draft.action} onchange={(e) => chooseAction(e.currentTarget.value)}>
          <option value="email">{t('automationen.rules.action.email')}</option>
          <option value="webhook">{t('automationen.rules.action.webhook')}</option>
          <option value="tool" disabled={!tools.length}>{t('automationen.rules.action.tool')}</option>
        </select>
      </div>

      {#if draft.action === 'email'}
        <div class="space-y-4 rounded-md border bg-muted/40 p-3">
          <div class="space-y-1.5">
            <Label for="rule-to">{t('automationen.rules.to')}</Label>
            <Input id="rule-to" bind:value={draft.config.to} placeholder="team@firma.de, {'{contact_email}'}" />
          </div>
          <div class="space-y-1.5">
            <Label for="rule-subject">{t('automationen.rules.subject')}</Label>
            <Input id="rule-subject" bind:value={draft.config.subject} />
          </div>
          <div class="space-y-1.5">
            <Label for="rule-text">{t('automationen.rules.text')}</Label>
            <Textarea id="rule-text" rows={4} bind:value={draft.config.text} />
          </div>
        </div>
      {:else if draft.action === 'webhook'}
        <div class="space-y-1.5 rounded-md border bg-muted/40 p-3">
          <Label for="rule-url">{t('automationen.rules.url')}</Label>
          <Input id="rule-url" type="url" bind:value={draft.config.url} placeholder="https://" />
        </div>
      {:else}
        <div class="space-y-4 rounded-md border bg-muted/40 p-3">
          <div class="space-y-1.5">
            <div class="flex items-center gap-1.5">
              <Label for="rule-tool">{t('automationen.rules.tool')}</Label>
              {#if tool?.description}<InfoHint text={tool.description} />{/if}
            </div>
            <select id="rule-tool" class={SELECT} value={draft.config.tool} onchange={(e) => (draft.config = { tool: e.currentTarget.value, arguments: {} })}>
              {#each tools as option (option.name)}<option value={option.name}>{option.title}</option>{/each}
            </select>
          </div>
          {#each toolFields as [name, schema] (`${draft.config.tool}:${name}`)}
            <ToolArgumentField
              {name}
              {schema}
              required={tool?.input_schema.required?.includes(name)}
              value={draft.config.arguments?.[name]}
              args={draft.config.arguments ?? {}}
              onchange={(value) => setArgument(name, value)}
            />
          {/each}
        </div>
      {/if}
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button disabled={busy || !draft.name.trim()} onclick={save}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
