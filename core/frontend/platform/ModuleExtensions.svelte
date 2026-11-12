<!--
  Die Erweiterungen eines Moduls, mit Schalter - auf der Einstellungsseite des Moduls selbst, nicht
  im Store und nicht (nur) unter Einstellungen → Module. So passt man ein Modul dort an, wo man es
  benutzt (Grundsatz „Funktionen als Erweiterungen“, `docs/konzept/erweiterungen.md`).

  Die Liste kommt vom Server (`/api/modules`), nicht aus der Registry: eine abgeschaltete
  Erweiterung hat dort keine Beiträge mehr, soll hier aber stehen, um sie wieder einzuschalten.
  Schalten dürfen nur Administratoren; für alle anderen erscheint der Abschnitt nicht.

  Mit `module="core"`: die Erweiterungen des Core (`core/extensions/`, etwa MCP) - unter
  Einstellungen → Module und Apps.
-->
<script lang="ts">
  import DataCatalogButton from '#core/platform/DataCatalogButton.svelte';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Badge } from '#design/ui/badge/index.ts';
  import { Switch } from '#design/ui/switch/index.ts';
  import InfoHint from '#design/InfoHint.svelte';
  import Hint from '#design/Hint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import {
    enabledIds,
    loadModules,
    setExtensionEnabled,
    type ManagedModule,
    type ModuleOverview
  } from '#core/api/modules.ts';
  import { rememberAvailable } from '#core/shell/moduleAvailability.ts';
  import { t, inLanguage } from '#core/i18n/i18n.svelte.ts';

  interface Props {
    /** Das Modul, dessen Erweiterungen gezeigt werden (`crm`), oder `core`. */
    module: string;
  }

  let { module }: Props = $props();

  let overview = $state<ModuleOverview | null>(null);
  let busy = $state<string | null>(null);
  /** Zählt Fehlversuche hoch, damit ein Schalter nach einem Fehler zurückspringt. */
  let attempt = $state(0);

  /** Der Core ist immer an - seine Erweiterungen schalten sich wie die eines eingeschalteten Moduls. */
  let mod = $derived<Pick<ManagedModule, 'enabled' | 'extensions'> | undefined>(
    module === 'core'
      ? overview?.core && { enabled: true, extensions: overview.core.extensions }
      : overview?.modules.find((m) => m.name === module)
  );

  onMount(async () => {
    try {
      overview = await loadModules();
    } catch {
      overview = null; // ohne Liste kein Abschnitt - die Seite selbst geht weiter
    }
  });

  async function toggle(name: string, label: string, enabled: boolean) {
    busy = name;
    try {
      overview = await setExtensionEnabled(module, name, enabled);
      rememberAvailable(enabledIds(overview.modules, overview.core, overview.product));
      toast.success(t(enabled ? 'modules.toast.enabled' : 'modules.toast.disabled', { name: label }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      attempt += 1;
    } finally {
      busy = null;
    }
  }
</script>

{#if overview?.can_manage && mod && mod.extensions.length}
  <SettingsSection
    title={t(module === 'core' ? 'modules.extensions.coreTitle' : 'modules.extensions.title')}
    description={t(module === 'core' ? 'modules.extensions.coreDescription' : 'modules.extensions.description')}
  >
    <ul class="space-y-4">
      {#each mod.extensions as ext (ext.id ?? ext.name)}
        {@const label = inLanguage(ext, 'label') || ext.name}
        <li class="flex items-center gap-2">
          <span class="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium {ext.enabled ? '' : 'text-muted-foreground'}">
            <span class="truncate">{label}</span>
            {#if inLanguage(ext, 'summary')}<InfoHint text={inLanguage(ext, 'summary')} />{/if}
          </span>
          {#if ext.missing?.length}
            <span class="text-xs text-muted-foreground">{t('modules.extensions.needs', { names: ext.missing.join(', ') })}</span>
          {/if}
          {#if ext.preview}
            <Hint text={t('modules.extensions.preview.hint')}>
              <Badge variant="outline" class="border-primary/50 text-primary">{t('modules.extensions.preview')}</Badge>
            </Hint>
          {:else if ext.stage === 'beta'}<Badge variant="secondary">{t('shell.channel.beta')}</Badge>{/if}
          {#if module !== 'core'}<DataCatalogButton id={ext.id ?? `${module}.${ext.name}`} {label} />{/if}
          <Badge variant="outline" class="font-mono text-[0.7rem]">{ext.version}</Badge>
          {#key `${ext.enabled}-${attempt}`}
            <Switch
              checked={ext.enabled}
              disabled={busy !== null || !mod.enabled || ext.error === true || (ext.missing?.length ?? 0) > 0}
              aria-label={t(ext.enabled ? 'modules.switch.off' : 'modules.switch.on', { name: label })}
              onCheckedChange={(value) => toggle(ext.name, label, value)}
            />
          {/key}
        </li>
      {/each}
    </ul>
  </SettingsSection>
{/if}
