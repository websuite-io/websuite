<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadCrmSettings, patchCrmSettings } from '#modules/crm/public/index.ts';
  import { listPhoneScripts, type ScriptChoice } from '#modules/scripts/public/index.ts';
  import { loadCallTypes, type CallType } from './calls';

  /**
   * Welches eigene Telefonskript zu welcher Anrufart gehört - je Konto (Skripte gehören einem
   * Konto). Gespeichert in den Einstellungen des CRM (`call_scripts`), wie vor der Erweiterung,
   * damit vorhandene Zuordnungen bleiben; jede Wahl gilt sofort.
   */
  let types = $state<CallType[]>([]);
  let scripts = $state<ScriptChoice[]>([]);
  let chosen = $state<Record<string, string>>({});

  onMount(async () => {
    const [loadedTypes, loadedScripts, settings] = await Promise.all([
      loadCallTypes().catch(() => []),
      listPhoneScripts().catch(() => []),
      loadCrmSettings()
    ]);
    types = loadedTypes;
    scripts = loadedScripts;
    chosen = settings.call_scripts;
  });

  async function choose(typeId: string, scriptId: string) {
    const next = { ...chosen, [typeId]: scriptId };
    try {
      await patchCrmSettings({ call_scripts: next });
      chosen = next;
      toast.success(t('crm.anrufe.call.scriptSaved'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<SettingsSection title={t('crm.anrufe.settings.calls')} description={t('crm.anrufe.settings.callsHint')}>
  {#if !scripts.length}
    <p class="text-sm text-muted-foreground">
      {t('crm.anrufe.call.noScripts.before')} <a href="/scripts" class="underline">{t('crm.anrufe.call.noScripts.link')}</a>
      {t('crm.anrufe.call.noScripts.after')}
    </p>
  {:else}
    <div class="grid gap-4 sm:grid-cols-2">
      {#each types as type (type.id)}
        <div class="space-y-1.5">
          <label class="text-sm font-medium" for="call-script-{type.id}">{type.name}</label>
          <select
            id="call-script-{type.id}"
            class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
            value={chosen[type.id] ?? ''}
            onchange={(e) => choose(type.id, e.currentTarget.value)}
          >
            <option value="">{t('crm.anrufe.call.noScript')}</option>
            {#each scripts as script (script.id)}<option value={script.id}>{script.title}</option>{/each}
          </select>
        </div>
      {/each}
    </div>
  {/if}
</SettingsSection>
