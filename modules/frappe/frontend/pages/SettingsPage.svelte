<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ExternalLink, RefreshCw } from '@lucide/svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { chooseFrappeConnection, loadFrappeStatus, type FrappeStatus } from '../api';

  /**
   * Die Einstellungen von Frappe: welche Verbindung die Instanz ist, was auf ihr installiert ist,
   * und welche Frappe-App jede Erweiterung der Module braucht – mit „da“ oder „fehlt“.
   * Nachinstalliert wird (noch) nicht von hier; der Tooltip an „fehlt“ sagt, wie es geht.
   */

  let status = $state<FrappeStatus | null>(null);
  let failed = $state('');
  let loading = $state(false);
  let connectionId = $state('');

  async function load() {
    loading = true;
    try {
      status = await loadFrappeStatus();
      connectionId = status.connection_id;
      failed = '';
    } catch (e) {
      failed = (e as Error).message || t('frappe.loadFailed');
    } finally {
      loading = false;
    }
  }

  onMount(async () => {
    const user = await requireUser();
    if (user?.is_staff) await load();
  });

  async function choose(id: string) {
    loading = true;
    try {
      status = await chooseFrappeConnection(id);
      toast.success(t('frappe.saved'));
    } catch (e) {
      toast.error((e as Error).message);
      if (status) connectionId = status.connection_id;
    } finally {
      loading = false;
    }
  }

  let deskUrl = $derived(status?.ok ? safeHref(status.desk_url) : undefined);

  /** Farbe und Text des Punkts je App einer Erweiterung. */
  function dot(installed: boolean | null, enabled: boolean): string {
    if (installed === null || !enabled) return 'bg-muted-foreground/40';
    return installed ? 'bg-success' : 'bg-destructive';
  }
  function dotText(app: string, installed: boolean | null): string {
    if (installed === null) return t('frappe.apps.unknown', { app });
    return t(installed ? 'frappe.apps.installed' : 'frappe.apps.missing', { app });
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('frappe.title')}</h1>
      {#if $currentUser?.is_staff}
        <div class="flex gap-2">
          <Hint text={t('frappe.reload')}>
            <Button variant="ghost" size="icon" onclick={load} disabled={loading} aria-label={t('frappe.reload')}>
              <RefreshCw size={16} class={loading ? 'animate-spin' : ''} />
            </Button>
          </Hint>
          {#if deskUrl}
            <Button href={deskUrl} target="_blank" rel="noopener">
              <ExternalLink size={16} class="mr-1" />{t('frappe.open')}
            </Button>
          {/if}
        </div>
      {/if}
    </div>

    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('frappe.adminOnly')}</p>
    {:else if failed}
      <p class="text-sm text-destructive">{failed}</p>
    {:else if !status}
      <Skeleton class="h-48 w-full" />
    {:else}
      <SettingsSection title={t('frappe.connection.title')} description={t('frappe.connection.hint')}>
        <ConnectionPicker kind="frappe" label={t('frappe.connection.frappe')} bind:value={connectionId} onchange={choose} />
        {#if status.error}<p class="text-sm text-destructive">{status.error}</p>{/if}
      </SettingsSection>

      <SettingsSection title={t('frappe.instance.title')} description={t('frappe.instance.hint')} card={false}>
        {#if !status.configured}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('frappe.instance.none')}</div>
        {:else if status.ok}
          <ul class="divide-y rounded-lg border bg-card">
            <li class="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-sm">
              <span class="text-muted-foreground">{t('frappe.instance.user')}</span>
              <span class="min-w-0 flex-1 truncate font-medium">{status.user}</span>
            </li>
            {#each status.apps as app (app.name)}
              {@const url = safeHref(app.url)}
              <li class="flex items-center gap-3 px-4 py-3">
                <div class="min-w-0 flex-1">
                  <p class="truncate text-sm font-medium">
                    {app.title}
                    <span class="hidden font-mono text-xs text-muted-foreground sm:inline">{app.name}</span>
                  </p>
                </div>
                <Badge variant="outline" class="shrink-0 font-mono">{app.version || '–'}</Badge>
                {#if url}
                  <Hint text={t('frappe.openApp', { name: app.title })}>
                    <Button variant="ghost" size="icon-sm" href={url} target="_blank" rel="noopener" aria-label={t('frappe.openApp', { name: app.title })}>
                      <ExternalLink size={15} />
                    </Button>
                  </Hint>
                {:else}
                  <span class="size-8 shrink-0" aria-hidden="true"></span>
                {/if}
              </li>
            {/each}
          </ul>
        {/if}
      </SettingsSection>

      <SettingsSection title={t('frappe.apps.title')} description={t('frappe.apps.hint')} card={false}>
        {#if status.requirements.length === 0}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('frappe.apps.none')}</div>
        {:else}
          <ul class="divide-y rounded-lg border bg-card">
            {#each status.requirements as row (row.module)}
              <li class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
                <div class="min-w-0 flex-1">
                  <p class="truncate text-sm font-medium {row.enabled ? '' : 'text-muted-foreground'}">
                    {row.label}
                    <span class="hidden font-mono text-xs text-muted-foreground sm:inline">{row.module}</span>
                  </p>
                </div>
                {#if !row.enabled}
                  <Badge variant="secondary" class="shrink-0">{t('frappe.apps.off')}</Badge>
                {/if}
                <div class="flex shrink-0 flex-wrap items-center gap-3">
                  {#each row.apps as app (app.name)}
                    <span class="inline-flex items-center gap-1.5 font-mono text-xs">
                      <Hint text={dotText(app.name, app.installed)}>
                        <span class="inline-block size-2 shrink-0 rounded-full {dot(app.installed, row.enabled)}" role="img" aria-label={dotText(app.name, app.installed)}></span>
                      </Hint>
                      {app.name}
                      {#if app.installed === false && row.enabled}
                        <InfoHint text={t('frappe.apps.install', { app: app.name })} />
                      {/if}
                    </span>
                  {/each}
                </div>
              </li>
            {/each}
          </ul>
        {/if}
      </SettingsSection>

      <ModuleExtensions module="frappe" />
    {/if}
  </div>
</PageShell>
