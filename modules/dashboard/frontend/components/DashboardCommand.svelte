<!--
  Eine Befehlspalette für zwei Zwecke:

  - **Suchen** (⌘K / Strg+K): Apps und Links öffnen, zwischen Seiten wechseln, Widgets
    hinzufügen - wie Raycast und Linear. Apps und Links öffnen im neuen Tab.
  - **Widget hinzufügen**: nur der Katalog, nach Familien gruppiert.

  Der Katalog kommt aus der Registry (`modules.widgets`); was ein Konto nicht
  sehen darf (`requires: 'staff'`), steht nicht darin.
-->
<script lang="ts">
  import * as Command from '#core/design/ui/command/index.ts';
  import { icon } from '#core/shell/icons.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { systemApps } from '#core/shell/systemApps.svelte.ts';
  import { WIDGET_CATEGORIES, WIDGET_CATEGORY_KEYS, type RegisteredWidget, type WidgetCategory } from '#core/shell/widgets.ts';
  import { goto } from '$app/navigation';
  import { LayoutDashboard } from '@lucide/svelte';
  import type { Board } from '../lib/layout';

  interface Props {
    open: boolean;
    mode: 'search' | 'add';
    catalog: RegisteredWidget[];
    boards: Board[];
    /** `config`: die Einstellung einer Variante („App: CRM“). */
    onadd: (widget: RegisteredWidget, config?: Record<string, unknown>) => void;
    onboard: (id: string) => void;
  }

  let { open = $bindable(), mode, catalog, boards, onadd, onboard }: Props = $props();

  const groups = $derived(
    (Object.keys(WIDGET_CATEGORIES) as WidgetCategory[])
      .map((category) => ({ category, items: catalog.filter((w) => w.category === category) }))
      .filter((g) => g.items.length)
  );

  /** Apps des Systems und Links - nach Name und Adresse zu finden. */
  const fremde = $derived(systemApps.ensure());

  function openExternal(url: string) {
    const safe = safeWebUrl(url);
    if (safe) window.open(safe, '_blank', 'noopener,noreferrer');
  }

  function run(action: () => void) {
    open = false;
    action();
  }
</script>

<Command.Dialog
  bind:open
  title={t(mode === 'add' ? 'dashboard.command.addTitle' : 'dashboard.command.searchTitle')}
  description={t(mode === 'add' ? 'dashboard.command.addDescription' : 'dashboard.command.searchDescription')}
>
  <Command.Input placeholder={t(mode === 'add' ? 'dashboard.command.addPlaceholder' : 'dashboard.command.searchPlaceholder')} />
  <Command.List>
    <Command.Empty>{t('dashboard.command.empty')}</Command.Empty>
    {#if mode === 'search'}
      <Command.Group heading={t('dashboard.command.apps')}>
        {#each modules.all as entry (entry.id)}
          {@const Icon = icon(entry.icon)}
          <Command.Item value="app {entry.label}" onSelect={() => run(() => goto(entry.href))}>
            <Icon /> {entry.label}
          </Command.Item>
        {/each}
      </Command.Group>
      {#if fremde.length}
        <Command.Group heading={t('shell.apps.server')}>
          {#each fremde as app (app.id)}
            {@const Icon = icon(app.icon)}
            <Command.Item value="link {app.label} {app.url}" onSelect={() => run(() => openExternal(app.url))}>
              {#if app.image}<img src={app.image} alt="" class="size-4 rounded-sm object-contain" />{:else}<Icon />{/if}
              {app.label}
            </Command.Item>
          {/each}
        </Command.Group>
      {/if}
      {#if boards.length > 1}
        <Command.Group heading={t('dashboard.command.pages')}>
          {#each boards as board (board.id)}
            <Command.Item value="seite {board.name}" onSelect={() => run(() => onboard(board.id))}>
              <LayoutDashboard /> {board.name}
            </Command.Item>
          {/each}
        </Command.Group>
      {/if}
    {/if}
    {#each groups as group (group.category)}
      <Command.Group heading={mode === 'add' ? t(WIDGET_CATEGORY_KEYS[group.category]) : t('dashboard.command.addIn', { category: t(WIDGET_CATEGORY_KEYS[group.category]) })}>
        {#each group.items as widget (widget.type)}
          <!-- Varianten stehen einzeln da („App: CRM“), das Widget selbst nur ohne Varianten. -->
          <!-- Nach Kennung, nicht nach Titel: zwei Kacheln „Postiz“ gibt es wirklich. -->
          {#each widget.variants?.() ?? [] as variant, i (variant.key ?? `${variant.title}#${i}`)}
            {@const Icon = icon(variant.icon ?? widget.icon)}
            <Command.Item
              value="widget {variant.title} {variant.description ? t(variant.description) : ''} {t(WIDGET_CATEGORY_KEYS[widget.category])}"
              onSelect={() => run(() => onadd(widget, variant.config))}
            >
              <Icon />
              <div class="flex min-w-0 flex-col">
                <span class="truncate">{variant.title}</span>
                {#if variant.description}
                  <span class="truncate text-xs text-muted-foreground">{t(variant.description)}</span>
                {/if}
              </div>
            </Command.Item>
          {/each}
          {#if !widget.variants}
            {@const Icon = icon(widget.icon)}
            <Command.Item
              value="widget {t(widget.title)} {t(widget.description)} {t(WIDGET_CATEGORY_KEYS[widget.category])}"
              onSelect={() => run(() => onadd(widget))}
            >
              <Icon />
              <div class="flex min-w-0 flex-col">
                <span class="truncate">{t(widget.title)}</span>
                <span class="truncate text-xs text-muted-foreground">{t(widget.description)}</span>
              </div>
              {#if widget.sample}
                <span class="ml-auto shrink-0 text-[0.65rem] text-muted-foreground">{t('dashboard.widget.sample')}</span>
              {/if}
            </Command.Item>
          {/if}
        {/each}
      </Command.Group>
    {/each}
  </Command.List>
</Command.Dialog>
