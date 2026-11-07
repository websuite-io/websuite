<script lang="ts">
  import { onMount } from 'svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { loadKeys, type KeyOverview } from '#core/api/keys.ts';

  /**
   * Einstellungen → Schnittstellen: ein Rahmen für Erweiterungen des Core am Platz
   * `core.settings.interfaces` - MCP für KI-Assistenten (`core.mcp`) und die API mit Schlüsseln
   * (`core.api_keys`). Die Seite lädt die eigenen Zugänge (`/api/keys`, Core) einmal für alle und
   * hält das frisch angelegte Geheimnis, damit MCP es für Claude Code zeigen kann.
   */

  let overview = $state<KeyOverview | null>(null);
  let loadError = $state('');
  /** Das frisch angelegte Geheimnis - nur bis die Seite verlassen wird. */
  let fresh = $state<{ name: string; secret: string } | null>(null);
  const empty = $derived(modules.contributions('core.settings.interfaces').length === 0);

  async function refresh() {
    try {
      overview = await loadKeys();
      loadError = '';
    } catch (error) {
      loadError = error instanceof Error ? error.message : String(error);
    }
  }

  onMount(refresh);
</script>

<div class="space-y-8">
  {#if loadError}
    <Alert variant="destructive">
      <AlertDescription>{t('api.loadFailed', { error: loadError })}</AlertDescription>
    </Alert>
  {/if}

  <!-- MCP (`core.mcp`) und API-Schlüssel (`core.api_keys`); aus heißt: kein Abschnitt. -->
  <Contributions
    name="core.settings.interfaces"
    props={{ overview, fresh, freshSecret: fresh?.secret ?? '', onchange: refresh, oncreated: (value: typeof fresh) => (fresh = value) }}
  />
  {#if empty}
    <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('api.none')}</div>
  {/if}
</div>
