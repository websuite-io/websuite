<script lang="ts">
  import { Database } from '@lucide/svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadModuleData, type ModuleData } from '#core/api/modules.ts';

  /**
   * „Daten“ an einem Modul oder einer Erweiterung: was es meldet (Ereignisse, mit Anzahl im
   * Ereignisspeicher), was sich abfragen lässt (Tabellen, Schnittstellen), mit welchen Diensten es
   * spricht (Verbindungen) und was es regelmäßig tut (Aufgaben). Aus `/api/modules/<id>/data`;
   * nur für Administratoren.
   */
  let { id, label }: { id: string; label: string } = $props();

  let open = $state(false);
  let data = $state<ModuleData | null>(null);
  let error = $state('');

  async function laden() {
    open = true;
    if (data) return;
    try {
      data = await loadModuleData(id);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  const zeit = (iso: string | null) => (iso ? new Date(iso).toLocaleString(language.locale) : '');
  const leer = $derived(
    data !== null &&
      !data.events.length && !data.tables.length && !data.connections.length && !data.schedules.length && !data.apis.length
  );
</script>

<Hint text={t('catalog.open', { name: label })}>
  <Button variant="ghost" size="icon-sm" aria-label={t('catalog.open', { name: label })} onclick={laden}>
    <Database class="size-4" />
  </Button>
</Hint>

<Sheet.Root bind:open>
  <Sheet.Content class="w-full overflow-y-auto sm:max-w-lg">
    <Sheet.Header>
      <Sheet.Title>{t('catalog.title', { name: label })}</Sheet.Title>
    </Sheet.Header>
    <div class="space-y-6 px-4 pb-6">
      {#if error}
        <p class="text-sm text-destructive">{error}</p>
      {:else if !data}
        <Skeleton class="h-40 w-full" />
      {:else if leer}
        <p class="text-sm text-muted-foreground">{t('catalog.empty')}</p>
      {:else}
        {#if data.events.length}
          <section class="space-y-2">
            <h3 class="text-sm font-medium">{t('catalog.events')}</h3>
            <ul class="space-y-2">
              {#each data.events as event (event.name)}
                <li class="space-y-1.5 rounded-md border bg-muted/40 p-3">
                  <div class="flex flex-wrap items-baseline justify-between gap-2">
                    <span class="text-sm">{t(event.label)} <span class="font-mono text-xs text-muted-foreground">{event.name}</span></span>
                    <span class="text-xs text-muted-foreground">
                      {t('catalog.count', { count: event.count })}{#if event.last_at} · {t('catalog.last', { time: zeit(event.last_at) })}{/if}
                    </span>
                  </div>
                  {#if event.fields.length}
                    <div class="flex flex-wrap gap-1">
                      {#each event.fields as field (field)}<Badge variant="outline" class="font-mono text-[0.7rem]">{field}</Badge>{/each}
                    </div>
                  {/if}
                </li>
              {/each}
            </ul>
          </section>
        {/if}
        {#if data.tables.length}
          <section class="space-y-2">
            <h3 class="text-sm font-medium">{t('catalog.tables')}</h3>
            <ul class="space-y-2">
              {#each data.tables as table (table.name)}
                <li class="space-y-1.5 rounded-md border bg-muted/40 p-3">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <span class="font-mono text-sm">{table.name}</span>
                    {#if table.shared}<Badge variant="secondary">{t('catalog.shared')}</Badge>{/if}
                    {#if table.read_only}<Badge variant="secondary">{t('catalog.readOnly')}</Badge>{/if}
                  </div>
                  <div class="flex flex-wrap gap-1">
                    {#each table.columns as column (column)}<Badge variant="outline" class="font-mono text-[0.7rem]">{column}</Badge>{/each}
                  </div>
                </li>
              {/each}
            </ul>
          </section>
        {/if}
        {#if data.connections.length}
          <section class="space-y-2">
            <h3 class="text-sm font-medium">{t('catalog.connections')}</h3>
            <ul class="space-y-2">
              {#each data.connections as kind (kind.kind)}
                <li class="rounded-md border bg-muted/40 p-3 text-sm">
                  {t(kind.label)}
                  <span class="text-muted-foreground"> · {kind.fields.map((f) => t(f.label)).join(', ')}</span>
                </li>
              {/each}
            </ul>
          </section>
        {/if}
        {#if data.schedules.length}
          <section class="space-y-2">
            <h3 class="text-sm font-medium">{t('catalog.schedules')}</h3>
            <ul class="space-y-1 text-sm">
              {#each data.schedules as schedule (schedule.name)}
                <li>
                  {t(schedule.label)}
                  <span class="text-muted-foreground">
                    · {schedule.every_minutes ? t('catalog.every', { minutes: schedule.every_minutes }) : t('catalog.manual')}
                  </span>
                </li>
              {/each}
            </ul>
          </section>
        {/if}
        {#if data.apis.length}
          <section class="space-y-2">
            <h3 class="text-sm font-medium">{t('catalog.apis')}</h3>
            <ul class="space-y-1">
              {#each data.apis as api (api)}<li class="font-mono text-sm">{api}</li>{/each}
            </ul>
          </section>
        {/if}
      {/if}
    </div>
  </Sheet.Content>
</Sheet.Root>
