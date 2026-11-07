<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { tableHref } from '#core/api/customTables.ts';
  import { customTables } from './customTablesState.svelte.ts';

  /** `/daten`: gleich die erste Tabelle - gibt es keine, ein Hinweis (Admins: anlegen). */
  let empty = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    const list = await customTables.load();
    const first = list.find((table) => table.in_menu) ?? list[0];
    if (first) await goto(tableHref(first), { replaceState: true });
    else empty = true;
  });
</script>

<PageShell>
  {#if empty}
    <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
      {t('data.empty')}
      {#if $currentUser?.is_staff}<Button size="sm" href="/settings?tab=anpassen&bereich=tabellen">{t('data.emptyAdmin')}</Button>{/if}
    </div>
  {:else}
    <Skeleton class="h-40 w-full" />
  {/if}
</PageShell>
