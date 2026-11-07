<!--
  Ein Link als Kachel - intern (`/settings`) oder nach aussen (`https://…`).
  Name, Adresse, Beschreibung und Symbol stehen in den Einstellungen.
-->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { icon } from '#core/shell/icons.ts';
  import { iconName } from '#core/shell/registry.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { Link } from '@lucide/svelte';
  import AppTile from '#core/design/AppTile.svelte';
  import { appPath, safeWebUrl } from '#core/design/safeHref.ts';
  import { toneOf } from '../lib/tone';

  let { config, size, editing }: WidgetProps<{ title?: string; url?: string; description?: string; icon?: string }> =
    $props();

  const raw = $derived(String(config.url ?? '').trim());
  // Nur Pfade der App (`appPath`: kein `//host`, kein `/\\host`) und http(s) - kein `javascript:`.
  const url = $derived((raw.startsWith('/') ? appPath(raw) : safeWebUrl(raw)) ?? '');
  const safe = $derived(Boolean(url));
  const external = $derived(/^https?:/i.test(url));
  /** Ein eigener Pfad ist eine Seite der App (`openPage`), eine fremde Adresse eine Webseite (`openLink`). */
  function openInWindow() {
    const title = String(config.title || host);
    const symbol = iconName(String(config.icon ?? (external ? 'Globe' : 'Link')));
    if (!external) return windowManager.openPage({ href: url, title, icon: symbol });
    windowManager.openLink({ url, title, icon: symbol });
  }

  const host = $derived.by(() => {
    try {
      return external ? new URL(url).host : url;
    } catch {
      return url;
    }
  });
</script>

{#if safe}
  <AppTile
    href={url}
    {external}
    title={String(config.title || host)}
    subtitle={String(config.description || host)}
    icon={icon(String(config.icon ?? (external ? 'Globe' : 'Link')))}
    tone={toneOf(url)}
    {size}
    {editing}
    onwindow={windowManager.available ? openInWindow : undefined}
  />
{:else}
  <div class="flex h-full flex-col items-center justify-center gap-1.5 p-4 text-center text-sm text-muted-foreground">
    <Link class="size-5" />
    <p>{t('dashboard.w.link.noUrl')}</p>
  </div>
{/if}
