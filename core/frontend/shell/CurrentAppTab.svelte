<script lang="ts">
  import { AppWindow, Database, LayoutDashboard, Settings, X } from '@lucide/svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import type { IconName } from '#core/shell/registry.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { appTab, tabKey } from '#core/shell/appTab.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Links in der Kopfzeile, neben dem App-Umschalter: immer das **Dashboard**, daneben die
   * **Vollbild-App** (höchstens eine, `appTab`) - dahinter die Fenster (Desktop, Steckplatz
   * `header-start`). Hervorgehoben ist nur, was man gerade sieht.
   *
   * Ein Klick holt die Seite nach vorn (offene Fenster gehen in die Leiste). An der App beim
   * Drüberfahren: „Als Fenster öffnen“ und „Schließen“.
   */
  const pfad = $derived(page.url.pathname);
  const key = $derived(tabKey(pfad, modules.active(pfad)?.id ?? null));

  // Jede besuchte App wird die Vollbild-App, mit der Seite, auf der man zuletzt war.
  $effect(() => {
    if (key && key !== 'dashboard') appTab.remember(key, pfad + page.url.search);
  });

  const app = $derived.by(() => {
    const merk = appTab.value;
    if (!merk) return null;
    if (merk.key === 'settings') return { ...merk, label: t('shell.settings'), Icon: Settings, iconName: 'Settings' as IconName };
    if (merk.key === 'daten') return { ...merk, label: t('data.title'), Icon: Database, iconName: 'Database' as IconName };
    const entry = modules.all.find((m) => m.id === merk.key);
    return entry ? { ...merk, label: entry.label, Icon: icon(entry.icon), iconName: entry.icon } : null;
  });

  /** Liegt ein Fenster offen über der Seite? Dann ist kein Reiter „vorn“. */
  const verdeckt = $derived(windowManager.visible.length > 0);
  const dashboardVorn = $derived(key === 'dashboard' && !verdeckt);
  const appVorn = $derived(!!app && key === app.key && !verdeckt);

  function zeige(event: MouseEvent, hier: boolean) {
    for (const win of windowManager.visible) windowManager.minimize(win.id);
    if (hier) event.preventDefault();
  }

  function alsFenster() {
    if (!app) return;
    windowManager.openPage({ href: app.href, title: app.label, icon: app.iconName });
    schliessen();
  }

  function schliessen() {
    const war = app?.key;
    appTab.forget();
    if (war && key === war) void goto('/dashboard');
  }

  // Ohne Fläche und ohne Rand: was vorn ist, steht hell (Schrift und Symbol), der Rest grau.
  const reiter =
    'relative flex h-9 min-w-0 items-center gap-1.5 rounded-full px-3 text-sm font-medium transition-colors pointer-coarse:h-11';
</script>

<a
  href="/dashboard"
  onclick={(e) => zeige(e, key === 'dashboard')}
  aria-current={dashboardVorn ? 'page' : undefined}
  title={t('shell.dashboard')}
  class="{reiter} {dashboardVorn ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'}"
>
  <LayoutDashboard class="size-4 shrink-0" />
  <span class="min-w-0 truncate max-sm:sr-only">{t('shell.dashboard')}</span>
</a>

{#if app}
  <div class="group relative flex min-w-0 items-center rounded-full" data-state={appVorn ? 'on' : undefined}>
    <a
      href={app.href}
      onclick={(e) => zeige(e, key === app.key)}
      aria-current={appVorn ? 'page' : undefined}
      title={key === app.key && verdeckt ? t('shell.tab.showPage', { name: app.label }) : app.label}
      class="{reiter} {appVorn ? 'text-foreground' : 'text-muted-foreground group-hover:text-foreground'}"
    >
      <app.Icon class="size-4 shrink-0" />
      <span class="min-w-0 truncate max-sm:sr-only">{app.label}</span>
    </a>
    <!-- Beim Drüberfahren (am Handy immer): als Fenster öffnen, schließen. Die Breite zieht
         auf statt zu springen; wer Bewegung abgeschaltet hat, sieht es sofort. -->
    <div class="grid grid-cols-[0fr] opacity-0 transition-[grid-template-columns,opacity] duration-200 ease-in-out motion-reduce:transition-none group-focus-within:grid-cols-[1fr] group-focus-within:opacity-100 group-hover:grid-cols-[1fr] group-hover:opacity-100 pointer-coarse:grid-cols-[1fr] pointer-coarse:opacity-100">
      <div class="flex min-w-0 items-center overflow-hidden">
        {#if windowManager.available && app.key !== 'settings'}
          <button
            type="button"
            onclick={alsFenster}
            title={t('shell.tab.toWindow', { name: app.label })}
            aria-label={t('shell.tab.toWindow', { name: app.label })}
            class="flex size-6 items-center justify-center rounded text-muted-foreground hover:bg-foreground/10 hover:text-foreground"
          >
            <AppWindow class="size-3.5" />
          </button>
        {/if}
        <button
          type="button"
          onclick={schliessen}
          title={t('shell.tab.close', { name: app.label })}
          aria-label={t('shell.tab.close', { name: app.label })}
          class="me-1 flex size-6 shrink-0 items-center justify-center rounded text-muted-foreground hover:bg-foreground/10 hover:text-foreground"
        >
          <X class="size-3.5" />
        </button>
      </div>
    </div>
  </div>
{/if}
