<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ExternalLink, Plug, Wand } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { loadConnections, type ConnectionKind } from '#core/api/connections.ts';
  import ConnectionDialog from '#core/platform/connections/ConnectionDialog.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import AppAccountDialog from '#core/platform/apps/AppAccountDialog.svelte';
  import AppTemplateInstall from '#core/platform/apps/AppTemplateInstall.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadFoundN8n, loadN8nSettings, saveN8nSettings, setupN8n, type FoundN8n, type N8nSettings } from './api';

  /**
   * n8n einrichten (Platz `automationen.settings`): welche Verbindung gilt. Gespeichert wird beim
   * Wählen. Läuft n8n auf diesem Server (Libre Workspace), steht es oben: „Einrichten“ legt bei einem
   * frisch installierten den Besitzer an und verbindet, „Verbinden“ trägt nur die Adresse ein. Fehlt
   * es, installiert „n8n installieren“ es über Libre Workspace (App-Vorlage `n8n`).
   */
  let settings = $state<N8nSettings | null>(null);
  let connectionId = $state('');
  let found = $state<FoundN8n[]>([]);
  let kinds = $state<ConnectionKind[]>([]);
  let dialogOpen = $state(false);
  let preset = $state<FoundN8n | null>(null);
  let setupFor = $state<FoundN8n | null>(null);
  let setupOpen = $state(false);
  /** Neu zeichnen, damit die Auswahl eine eben angelegte Verbindung kennt. */
  let pickerKey = $state(0);

  onMount(async () => {
    try {
      settings = await loadN8nSettings();
      connectionId = settings.connection_id;
    } catch (e) {
      toast.error((e as Error).message);
      return;
    }
    found = await loadFoundN8n().catch(() => []);
    kinds = (await loadConnections().catch(() => null))?.kinds ?? [];
  });

  async function choose(id: string) {
    try {
      settings = await saveN8nSettings(id);
      connectionId = settings.connection_id;
      toast.success(t('automationen.n8n.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
      connectionId = settings?.connection_id ?? '';
    }
  }

  async function connected(id: string) {
    pickerKey += 1;
    found = await loadFoundN8n().catch(() => found);
    if (id) await choose(id);
  }

  let open = $derived(found.filter((app) => !app.connected));

  async function setup(account: { email: string; password: string }) {
    if (!setupFor) return;
    settings = await setupN8n(setupFor.url, account);
    connectionId = settings.connection_id;
    pickerKey += 1;
    found = await loadFoundN8n().catch(() => found);
  }
</script>

<SettingsSection title={t('automationen.n8n.settings.title')} description={t('automationen.n8n.settings.hint')}>
  {#if !settings}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      {#each open as app (app.url)}
        <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-muted/40 p-3">
          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <p class="truncate text-sm font-medium">{t('automationen.n8n.found', { label: app.label })}</p>
              <InfoHint text={t('automationen.n8n.found.hint')} />
            </div>
            <p class="truncate text-xs text-muted-foreground">{app.url}</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onclick={() => { setupFor = app; setupOpen = true; }}>
              <Wand size={16} class="mr-1" />{t('automationen.n8n.found.setup')}
            </Button>
            <Button variant="ghost" size="sm" disabled={!kinds.length} onclick={() => { preset = app; dialogOpen = true; }}>
              <Plug size={16} class="mr-1" />{t('automationen.n8n.found.connect')}
            </Button>
          </div>
        </div>
      {/each}
      {#key pickerKey}
        <ConnectionPicker kind="n8n" label={t('automationen.n8n.connection.n8n')} bind:value={connectionId} onchange={choose} />
      {/key}
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt class="text-muted-foreground">{t('automationen.n8n.settings.credential')}</dt>
        <dd>{settings.has_credential ? t('automationen.n8n.settings.credentialYes') : t('automationen.n8n.settings.credentialNo')}</dd>
      </dl>
      {#if settings.url}
        <div class="flex flex-wrap gap-2">
          <Button variant="outline" href={settings.url} target="_blank" rel="noopener noreferrer">
            <ExternalLink size={16} class="mr-1" />{t('automationen.n8n.settings.open')}
          </Button>
        </div>
      {:else if !found.length}
        <AppTemplateInstall template="n8n" name="n8n" oninstalled={() => connected('')} />
      {/if}
    </div>
  {/if}
</SettingsSection>

{#if kinds.length}
  <ConnectionDialog
    bind:open={dialogOpen}
    {kinds}
    kind="n8n"
    url={preset?.url ?? ''}
    label={preset?.label ?? ''}
    onsaved={(_overview, id) => connected(id)}
  />
{/if}

<AppAccountDialog bind:open={setupOpen} name="n8n" onsubmit={setup} />
