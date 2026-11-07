<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Bot, Check, Copy, Plug, Terminal, TriangleAlert } from '@lucide/svelte';
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { revokeKey, type AccessKey, type KeyOverview } from '#core/api/keys.ts';
  import { canExport } from '#core/auth/auth.ts';
  import { loadInfo } from '#core/api/info.ts';
  import { BRAND } from '#core/design/brand/brand.ts';

  /**
   * MCP für KI-Assistenten (Platz `core.settings.interfaces`, Erweiterung `core.mcp`): Adresse,
   * claude.ai und Claude Code, verbundene Dienste. Die Schlüssel selbst bleiben im Core
   * (Einstellungen → Schnittstellen); ein eben angelegter steht schon im Befehl für Claude Code.
   */
  let {
    overview,
    freshSecret = '',
    onchange
  }: { overview: KeyOverview | null; freshSecret?: string; onchange: () => void | Promise<void> } = $props();

  let copied = $state<string | null>(null);

  let connected = $derived(overview?.keys.filter((k) => k.kind === 'oauth') ?? []);
  /** claude.ai braucht HTTPS und eine Adresse, die aus dem Internet erreichbar ist. */
  let reachable = $derived(
    !!overview && overview.mcp_url.startsWith('https://') && !/localhost|127\.0\.0\.1/.test(overview.mcp_url)
  );
  /** Der Name des Servers in Claude Code - der des Produkts, klein und ohne Leerzeichen (`websuite`). */
  const serverName = BRAND.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'mcp';
  /** Im Container die Vorsilbe seiner Einstellungen (`WEBSUITE`) - die Adresse steht dann in `WEBSUITE_URL`. */
  let container = $state('');
  onMount(() => {
    loadInfo().then(
      (info) => (container = info.runtime.container ?? ''),
      () => {}
    );
  });
  let claudeCodeCommand = $derived(
    overview
      ? `claude mcp add --transport http ${serverName} ${overview.mcp_url} --header "Authorization: Bearer ${freshSecret || t('api.keyPlaceholder')}"`
      : ''
  );

  async function copy(text: string, id: string) {
    try {
      await navigator.clipboard.writeText(text);
      copied = id;
      setTimeout(() => (copied = copied === id ? null : copied), 1500);
    } catch {
      toast.error(t('api.copyFailed'));
    }
  }

  async function disconnect(key: AccessKey) {
    const confirmed = await confirmAction({
      title: t('core.mcp.disconnect.title', { name: key.name }),
      description: t('core.mcp.disconnect.text'),
      confirmLabel: t('core.mcp.disconnect.action'),
      destructive: true
    });
    if (!confirmed) return;
    try {
      await revokeKey(key.id);
      await onchange();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  function when(iso: string | null): string {
    if (!iso) return t('api.never');
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  }
</script>

{#snippet codeLine(text: string, id: string)}
  <div class="flex items-stretch gap-2">
    <code class="min-w-0 flex-1 overflow-x-auto rounded-md border bg-muted/50 px-3 py-2 font-mono text-xs whitespace-nowrap">{text}</code>
    <Button variant="outline" size="sm" class="h-auto px-2.5" aria-label={t('api.copy')} onclick={() => copy(text, id)}>
      {#if copied === id}<Check size={14} />{:else}<Copy size={14} />{/if}
    </Button>
  </div>
{/snippet}

<SettingsSection title={t('core.mcp.title')} description={t('core.mcp.description')}>
  {#if overview}
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label>{t('core.mcp.address')}</Label>
        {@render codeLine(overview.mcp_url, 'mcp')}
      </div>

      <!-- Verbinden nur mit dem Recht „Daten exportieren“ (`core.export`) - die Freigabe prüft es auch. -->
      {#if $canExport}
        <!-- Kästen statt Karten: keine Karte in einer Karte (Designrichtlinie). -->
        <!-- `min-w-0` an den Kästen: sonst macht die lange Befehlszeile das Raster so breit wie sie selbst. -->
        <div class="grid items-start gap-4 lg:grid-cols-2">
          <div class="min-w-0 space-y-2 rounded-md border bg-muted/40 p-3">
            <h3 class="flex items-center gap-2 text-sm font-medium"><Bot size={16} class="text-primary" /> claude.ai</h3>
            <p class="text-sm text-muted-foreground">
              {t('core.mcp.claudeAi.before')} <em>{t('core.mcp.claudeAi.addConnector')}</em> {t('core.mcp.claudeAi.after')}
            </p>
            {#if !reachable}
              <Alert>
                <TriangleAlert size={16} />
                <AlertTitle>{t('core.mcp.unreachable.title')}</AlertTitle>
                <AlertDescription>
                  {#if container}
                    {t('core.mcp.unreachable.container.before')} <code>{container}_URL</code>{t('core.mcp.unreachable.container.after')}
                  {:else}
                    {t('core.mcp.unreachable.text')}
                  {/if}
                </AlertDescription>
              </Alert>
            {/if}
          </div>

          <div class="min-w-0 space-y-2 rounded-md border bg-muted/40 p-3">
            <h3 class="flex items-center gap-2 text-sm font-medium"><Terminal size={16} class="text-primary" /> Claude Code</h3>
            <p class="text-sm text-muted-foreground">{t('core.mcp.claudeCode.text')}</p>
            {@render codeLine(claudeCodeCommand, 'claude-code')}
          </div>
        </div>
      {/if}

      {#if connected.length > 0}
        <div class="space-y-2">
          <Label>{t('core.mcp.connected.title')}</Label>
          <ul class="divide-y rounded-lg border">
            {#each connected as key (key.id)}
              <li class="flex flex-wrap items-center gap-3 px-4 py-3">
                <Plug size={16} class="text-muted-foreground" />
                <div class="min-w-0 flex-1">
                  <p class="font-medium">{key.name}</p>
                  <p class="text-xs text-muted-foreground">{t('core.mcp.connected.meta', { created: when(key.created_at), used: when(key.last_used_at) })}</p>
                </div>
                <Badge variant={key.scope === 'write' ? 'secondary' : 'outline'}>{t(key.scope === 'write' ? 'api.scope.write' : 'api.scope.read')}</Badge>
                <Button variant="ghost" size="sm" onclick={() => disconnect(key)}>{t('core.mcp.disconnect.action')}</Button>
              </li>
            {/each}
          </ul>
        </div>
      {/if}
    </div>
  {/if}
</SettingsSection>
