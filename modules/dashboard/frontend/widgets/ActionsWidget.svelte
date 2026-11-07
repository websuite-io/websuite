<!--
  Schnellaktionen - echte, und nur, was der Server ohnehin prüft: Sicherung
  herunterladen, Einstellungen öffnen, und für Administratoren Module ein- und
  ausschalten (`/api/modules`, `is_staff` am Server). Eine Aktion, die der
  Server nicht absichert, gehört nicht hierher.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { exportUrl } from '#core/api/account.ts';
  import { loadModules, setModuleEnabled, type ManagedModule } from '#core/api/modules.ts';
  import { rememberAvailable } from '#core/shell/moduleAvailability.ts';
  import { Download, Settings } from '@lucide/svelte';

  let {}: WidgetProps = $props();
  let list = $state<ManagedModule[]>([]);
  let canManage = $state(false);
  let busy = $state<string | null>(null);

  onMount(async () => {
    try {
      const overview = await loadModules();
      list = overview.modules.filter((m) => m.kind !== 'system');
      canManage = overview.can_manage;
    } catch {
      /* Ohne Liste bleiben die übrigen Aktionen. */
    }
  });

  async function toggle(mod: ManagedModule, enabled: boolean) {
    busy = mod.name;
    try {
      const overview = await setModuleEnabled(mod.name, enabled);
      list = overview.modules.filter((m) => m.kind !== 'system');
      rememberAvailable(overview.modules.filter((m) => m.enabled).map((m) => m.name));
      toast.success(t(enabled ? 'dashboard.w.actions.switchedOn' : 'dashboard.w.actions.switchedOff', { name: mod.label }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      list = [...list];
    } finally {
      busy = null;
    }
  }
</script>

<div class="space-y-3">
  <div class="flex flex-wrap gap-2">
    <Button size="sm" variant="outline" href={exportUrl('zip')}><Download /> {t('dashboard.w.actions.backup')}</Button>
    <Button size="sm" variant="outline" href="/settings"><Settings /> {t('dashboard.w.actions.settings')}</Button>
  </div>
  {#if canManage && list.length}
    <ul class="space-y-1.5 text-sm">
      {#each list as mod (mod.name + mod.enabled)}
        <li class="flex items-center justify-between gap-2">
          <span class="truncate">{mod.label}</span>
          <Switch
            checked={mod.enabled}
            disabled={busy !== null}
            aria-label={t(mod.enabled ? 'dashboard.w.actions.off' : 'dashboard.w.actions.on', { name: mod.label })}
            onCheckedChange={(v) => toggle(mod, v)}
          />
        </li>
      {/each}
    </ul>
  {/if}
</div>
