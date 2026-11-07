<!-- Eine App als Kachel - echte Daten: ihr Eintrag in der Registry (Name, Symbol, Unterseiten). -->
<script lang="ts">
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { systemApps, windowable } from '#core/shell/systemApps.svelte.ts';
  import { PackageX } from '@lucide/svelte';
  import AppTile from '#core/design/AppTile.svelte';
  import { toneOfIndex } from '../lib/tone';

  let { config, size, editing }: WidgetProps<{ app?: string }> = $props();

  // `all`: nur eingeschaltete Apps - eine abgeschaltete zeigt hier „nicht verfügbar“.
  const index = $derived(modules.all.findIndex((m) => m.id === config.app));
  const entry = $derived(index >= 0 ? modules.all[index] : undefined);
  // Sonst eine App des Systems (Nextcloud, Bitwarden …) - `ensure` lädt sie beim ersten Mal.
  const fremd = $derived(entry ? undefined : systemApps.ensure().find((a) => a.id === config.app));
  const fremdImFenster = $derived(Boolean(fremd && windowable(fremd, windowManager.available)));
  const open = (link: { url: string; title: string }) => windowManager.openLink(link);
</script>

{#if entry}
  <!-- Dieselbe Kachel wie für die Apps von Libre Workspace (`AppTile` im Core). -->
  <AppTile
    href={entry.href}
    title={entry.label}
    subtitle={entry.description ? t(entry.description) : undefined}
    icon={icon(entry.icon)}
    image={entry.image}
    tone={toneOfIndex(index)}
    {size}
    {editing}
    onwindow={windowManager.available
      ? () => windowManager.openPage({ href: entry.href, title: entry.label, icon: entry.icon })
      : undefined}
  />
{:else if fremd}
  <AppTile
    href={safeWebUrl(fremd.url) ?? '#'}
    external
    title={fremd.label}
    subtitle={fremd.description || undefined}
    icon={icon(fremd.icon)}
    image={fremd.image || undefined}
    tone={2}
    {size}
    {editing}
    onwindow={fremdImFenster ? () => fremd && open({ url: fremd.url, title: fremd.label }) : undefined}
  />
{:else}
  <div class="flex h-full flex-col items-center justify-center gap-1.5 p-4 text-center text-sm text-muted-foreground">
    <PackageX class="size-5" />
    <p>{t(config.app ? 'dashboard.w.app.missing' : 'dashboard.w.app.none')}</p>
  </div>
{/if}
