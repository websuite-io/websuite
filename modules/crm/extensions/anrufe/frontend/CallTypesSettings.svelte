<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ArrowDown, ArrowUp, Plus, Trash2 } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { OUTCOMES } from '#modules/scripts/public/index.ts';
  import { LEAD_STATUSES } from '#modules/crm/public/index.ts';
  import { createCallType, deleteCallType, loadCallTypes, updateCallType, type CallType } from './calls';

  /**
   * Anruftypen - nur für Admins, gilt fürs Team: anlegen, umbenennen, ordnen,
   * löschen, und je Typ, welcher Status aus welchem Ergebnis im Skript folgt.
   * Alles wirkt sofort.
   */

  let types = $state<CallType[]>([]);
  let newName = $state('');

  onMount(async () => {
    types = await loadCallTypes().catch(() => []);
  });

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      types = await loadCallTypes();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function add() {
    const name = newName.trim();
    if (!name) return;
    newName = '';
    void run(() => createCallType(name));
  }

  function move(index: number, by: -1 | 1) {
    const other = types[index + by];
    const type = types[index];
    if (!other) return;
    void run(async () => {
      await updateCallType(type.id, { position: other.position });
      await updateCallType(other.id, { position: type.position });
    });
  }

  async function remove(type: CallType) {
    const ok = await confirmAction({
      title: t('crm.anrufe.callTypes.delete.title', { name: type.name }),
      description: t('crm.anrufe.callTypes.delete.description'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (ok) void run(() => deleteCallType(type.id));
  }

  function mapOutcome(type: CallType, outcome: string, status: string) {
    const next = { ...type.outcome_status };
    if (status) next[outcome] = status;
    else delete next[outcome];
    void run(() => updateCallType(type.id, { outcome_status: next }));
  }
</script>

<div class="space-y-8">
  <SettingsSection title={t('crm.anrufe.callTypes.title')} description={t('crm.anrufe.callTypes.hint')}>
    <div class="space-y-4">
      <ul class="divide-y rounded-md border">
        {#each types as type, i (type.id)}
          <li class="flex items-center gap-2 p-2">
            <Input
              class="h-8 flex-1"
              value={type.name}
              aria-label={t('crm.anrufe.callTypes.name')}
              onchange={(e) => {
                const name = e.currentTarget.value.trim();
                if (name && name !== type.name) void run(() => updateCallType(type.id, { name }));
              }}
            />
            <Hint text={t('crm.anrufe.callTypes.up')}>
              <Button variant="ghost" size="icon" disabled={i === 0} onclick={() => move(i, -1)} aria-label={t('crm.anrufe.callTypes.up')}><ArrowUp size={16} /></Button>
            </Hint>
            <Hint text={t('crm.anrufe.callTypes.down')}>
              <Button variant="ghost" size="icon" disabled={i === types.length - 1} onclick={() => move(i, 1)} aria-label={t('crm.anrufe.callTypes.down')}><ArrowDown size={16} /></Button>
            </Hint>
            <Hint text={t('common.delete')}>
              <Button variant="ghost" size="icon" onclick={() => remove(type)} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
            </Hint>
          </li>
        {/each}
      </ul>
      <form class="flex gap-2" onsubmit={(e) => { e.preventDefault(); add(); }}>
        <Input class="flex-1" placeholder={t('crm.anrufe.callTypes.newPlaceholder')} bind:value={newName} />
        <Button type="submit" variant="outline" disabled={!newName.trim()}><Plus size={16} class="mr-1" />{t('crm.anrufe.callTypes.add')}</Button>
      </form>
    </div>
  </SettingsSection>

  {#if types.length}
    <SettingsSection title={t('crm.anrufe.callTypes.outcomes')} description={t('crm.anrufe.callTypes.outcomesHint')}>
      <div class="overflow-x-auto rounded-md border">
        <table class="w-full text-sm">
          <thead class="text-left text-xs text-muted-foreground">
            <tr class="border-b">
              <th class="p-2 font-medium">{t('crm.anrufe.callTypes.outcome')}</th>
              {#each types as type (type.id)}<th class="p-2 font-medium whitespace-nowrap">{type.name}</th>{/each}
            </tr>
          </thead>
          <tbody class="divide-y">
            {#each OUTCOMES as outcome (outcome.value)}
              <tr>
                <td class="p-2 whitespace-nowrap">{t(outcome.labelKey)}</td>
                {#each types as type (type.id)}
                  <td class="p-2">
                    <select
                      class="h-8 min-w-36 rounded-md border border-input bg-background px-2 text-sm"
                      value={type.outcome_status[outcome.value] ?? ''}
                      onchange={(e) => mapOutcome(type, outcome.value, e.currentTarget.value)}
                      aria-label="{type.name}: {t(outcome.labelKey)}"
                    >
                      <option value="">{t('crm.anrufe.callTypes.keep')}</option>
                      {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t(status.labelKey)}</option>{/each}
                    </select>
                  </td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </SettingsSection>
  {/if}
</div>
