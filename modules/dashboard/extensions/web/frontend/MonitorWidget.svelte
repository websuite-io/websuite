<!--
  Dienste: je Eintrag ein Punkt für den Zustand (Tooltip: Status oder Fehler), Name als Link und
  die Antwortzeit. Geprüft wird am Server (`/api/dashboard/web/monitor`, 60 s zwischengespeichert),
  hier jede Minute neu. Adressen im eigenen Netz nur, wenn ein Administrator es freigibt.
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { icon } from '#core/shell/icons.ts';
  import { isIconName } from '#core/shell/registry.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { Pencil } from '@lucide/svelte';
  import SitesDialog from './SitesDialog.svelte';
  import { checkSites, normalizeSites, siteLabel, type Site, type SiteState } from './web';

  const MAX = 20;
  let { config, setConfig, report, editing }: WidgetProps<{ sites?: Site[]; private?: boolean }> = $props();
  const sites = $derived(normalizeSites(config.sites, MAX));
  let states = $state<Record<string, SiteState>>({});
  /** Der ganze Abruf scheiterte (nicht ein einzelner Dienst) - Dashboard 1.0, `WidgetNotice`. */
  let failed = $state('');
  let open = $state(false);
  const isStaff = $derived(Boolean($currentUser?.is_staff));

  async function refresh(list: Site[], allowPrivate: boolean) {
    if (!list.length) {
      failed = '';
      return report(null);
    }
    try {
      const body = await checkSites(list, allowPrivate);
      states = Object.fromEntries(body.sites.map((s) => [s.url, s]));
      failed = '';
      const down = body.sites.filter((s) => !s.ok).length;
      report(down ? { tone: 'error', label: t('dashboard.web.monitor.someDown', { count: down }) } : { tone: 'ok', label: t('dashboard.web.monitor.allUp') });
    } catch (e) {
      failed = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.web.monitor.failed') });
    }
  }

  $effect(() => {
    const list = sites;
    const allowPrivate = config.private === true;
    void refresh(list, allowPrivate);
    const timer = setInterval(() => refresh(list, allowPrivate), 60_000);
    return () => clearInterval(timer);
  });

  function tooltip(state: SiteState | undefined): string {
    if (!state) return t('dashboard.web.loading');
    if (state.error) return state.error;
    return t(state.ok ? 'dashboard.web.monitor.up' : 'dashboard.web.monitor.down', { status: state.status ?? '–' });
  }
</script>

<div class="group/monitor relative h-full">
  {#if sites.length === 0}
    <WidgetNotice kind="setup" text={t('dashboard.web.monitor.none')} action={{ label: t('dashboard.web.monitor.empty'), onclick: () => (open = true) }} />
  {:else if failed && Object.keys(states).length === 0}
    <WidgetNotice kind="error" text={t('dashboard.web.monitor.failed')} detail={failed} action={{ label: t('dashboard.web.monitor.edit'), onclick: () => (open = true) }} />
  {:else}
    <ScrollArea class="h-full">
      <ul class="space-y-1.5 pr-8 text-sm {editing ? 'pointer-events-none' : ''}">
        {#each sites as site (site.url)}
          {@const state = states[site.url]}
          {@const Icon = isIconName(site.icon) ? icon(site.icon) : null}
          <li class="flex items-center gap-2">
            <Hint text={tooltip(state)}>
              <span
                class="size-2 shrink-0 rounded-full {!state ? 'bg-muted-foreground/40' : state.ok ? 'bg-success' : 'bg-destructive'}"
                role="img"
                aria-label={tooltip(state)}
              ></span>
            </Hint>
            {#if Icon}<Icon class="size-4 shrink-0 text-muted-foreground" />{/if}
            <a href={safeWebUrl(site.url)} target="_blank" rel="noopener noreferrer" class="min-w-0 flex-1 truncate hover:underline">
              {siteLabel(site)}
            </a>
            <span class="text-xs text-muted-foreground tabular-nums">{state?.ms != null ? `${state.ms} ms` : ''}</span>
          </li>
        {/each}
      </ul>
    </ScrollArea>
    <div class="absolute top-0 right-0 opacity-0 transition-opacity group-hover/monitor:opacity-100 focus-within:opacity-100 {editing ? 'opacity-100' : ''}">
      <Hint text={t('dashboard.web.monitor.edit')}>
        <Button variant="ghost" size="icon-xs" aria-label={t('dashboard.web.monitor.edit')} onclick={() => (open = true)}><Pencil /></Button>
      </Hint>
    </div>
  {/if}
</div>

<SitesDialog
  bind:open
  title={t('dashboard.web.monitor.title')}
  items={sites}
  limit={MAX}
  named
  showPrivate={isStaff}
  allowPrivate={config.private === true}
  onsave={(next, allowPrivate) => setConfig({ sites: next, private: isStaff ? allowPrivate : config.private === true })}
/>
