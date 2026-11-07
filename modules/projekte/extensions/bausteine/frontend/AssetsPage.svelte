<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { Pencil, Plus, Trash2 } from '@lucide/svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { deleteType, loadAssets, loadTypes, type Asset, type AssetType } from './api.svelte';
  import { assetHref, stateOf, type AssetState } from './logic';
  import StateDot from './StateDot.svelte';

  /**
   * Bausteine (`/projekte/bausteine`): oben die Bausteinarten (anlegen und ändern nur mit dem Recht
   * `projekte.bausteine.arten`), darunter alle Bausteine aller Kunden mit Stand. Art und Baustein haben je
   * eine eigene Seite (`/projekte/bausteine/art/<id>`, `/projekte/bausteine/<id>`); die alten Adressen
   * `?art=<id>` und `?baustein=<id>` leiten dorthin weiter. Je Baustein ein Platz für weitere Stände
   * (`projekte.bausteine.asset.state`, Prop `assetId`) - etwa der im Kunden-Portal (`kundenportal.bausteine`).
   */
  const RIGHT = 'projekte.bausteine.arten';

  let types = $state<AssetType[]>([]);
  let assets = $state<Asset[]>([]);
  let loading = $state(true);
  let filter = $state<'all' | AssetState>('all');
  let query = $state('');

  let canEdit = $derived(Boolean($currentUser?.is_staff || $currentUser?.rights?.includes(RIGHT)));
  let counts = $derived(
    new Map(types.map((type) => [type.id, assets.filter((a) => a.asset_type_id === type.id && stateOf(a) === 'ready').length]))
  );
  let shown = $derived(
    assets.filter((asset) => {
      if (filter !== 'all' && stateOf(asset) !== filter) return false;
      const text = query.trim().toLowerCase();
      return !text || `${asset.asset_type_name} ${asset.organization_name}`.toLowerCase().includes(text);
    })
  );

  onMount(async () => {
    if (!(await requireUser())) return;
    const wantedType = page.url.searchParams.get('art');
    const wantedAsset = page.url.searchParams.get('baustein');
    if (wantedType) return goto(`/projekte/bausteine/art/${encodeURIComponent(wantedType)}`, { replace: true });
    if (wantedAsset) return goto(`/projekte/bausteine/${encodeURIComponent(wantedAsset)}`, { replace: true });
    await refresh();
  });

  async function refresh() {
    try {
      [types, assets] = await Promise.all([loadTypes(), loadAssets()]);
    } catch (e) {
      toast.error(t('projekte.bausteine.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  async function removeType(type: AssetType) {
    const ok = await confirmAction({
      title: t('projekte.bausteine.types.deleteTitle'),
      description: t('projekte.bausteine.types.deleteDescription', { name: type.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteType(type.id);
      toast.success(t('projekte.bausteine.types.deleted'));
      await refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const day = (iso: string) => new Date(iso).toLocaleDateString(language.locale);
  let filters = $derived([
    { value: 'all' as const, label: t('projekte.bausteine.filter.all') },
    { value: 'ready' as const, label: t('projekte.bausteine.state.ready') },
    { value: 'draft' as const, label: t('projekte.bausteine.state.draft') },
    { value: 'stale' as const, label: t('projekte.bausteine.state.stale') }
  ]);
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('projekte.bausteine.title')}<InfoHint text={t('projekte.bausteine.hint')} /></h1>
      {#if canEdit}<Button href="/projekte/bausteine/art/neu"><Plus />{t('projekte.bausteine.types.create')}</Button>{/if}
    </div>

    <section class="space-y-4">
      <h2 class="text-lg font-semibold tracking-tight">{t('projekte.bausteine.types.title')}</h2>
      {#if loading}
        <div class="space-y-2"><Skeleton class="h-14 w-full" /><Skeleton class="h-14 w-full" /></div>
      {:else if !types.length}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('projekte.bausteine.types.none')}</div>
      {:else}
        <ul class="divide-y rounded-lg border bg-card">
          {#each types as type (type.id)}
            <li class="flex items-center gap-3 px-4 py-3 text-sm">
              <div class="min-w-0 flex-1">
                {#if canEdit}
                  <a href="/projekte/bausteine/art/{type.id}" class="block truncate font-medium hover:underline">{type.name}</a>
                {:else}
                  <p class="truncate font-medium">{type.name}</p>
                {/if}
                <p class="truncate text-xs text-muted-foreground">
                  {t('projekte.bausteine.types.meta', { sections: Math.max(type.sections?.length ?? 0, type.questions.length ? 1 : 0), questions: type.questions.length, ready: counts.get(type.id) ?? 0 })}{#if type.valid_months}{' · '}{t('projekte.bausteine.types.validFor', { months: type.valid_months })}{/if}{#if type.company_name}{' · '}{type.company_name}{/if}
                </p>
              </div>
              {#if canEdit}
                <Hint text={t('projekte.bausteine.types.edit')}>
                  <Button variant="ghost" size="icon" aria-label={t('projekte.bausteine.types.edit')} href="/projekte/bausteine/art/{type.id}"><Pencil size={16} /></Button>
                </Hint>
                <Hint text={t('common.delete')}>
                  <Button variant="ghost" size="icon" aria-label={t('common.delete')} onclick={() => removeType(type)}><Trash2 size={16} /></Button>
                </Hint>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </section>

    <section class="space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-lg font-semibold tracking-tight">{t('projekte.bausteine.assets')}</h2>
        <ToggleGroup label={t('projekte.bausteine.filter.label')} value={filter} onchange={(v) => (filter = v)} options={filters} />
      </div>
      <Input type="search" placeholder={t('projekte.bausteine.search')} aria-label={t('projekte.bausteine.search')} bind:value={query} />
      {#if !loading && !shown.length}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('projekte.bausteine.none')}</div>
      {:else if shown.length}
        <ul class="divide-y rounded-lg border bg-card">
          {#each shown as asset (asset.id)}
            <li class="flex items-center gap-3 px-4 py-3 text-sm">
              <StateDot state={stateOf(asset)} />
              <a href={assetHref({ assetId: asset.id, typeId: asset.asset_type_id, organizationId: asset.organization_id })} class="group min-w-0 flex-1">
                <p class="truncate font-medium group-hover:underline">{asset.asset_type_name}</p>
                <p class="truncate text-xs text-muted-foreground">
                  {asset.organization_name}{#if asset.version}{' · '}{t('projekte.bausteine.version', { version: asset.version })}{/if}
                </p>
              </a>
              <Contributions name="projekte.bausteine.asset.state" props={{ assetId: asset.id }} />
              <span class="hidden shrink-0 text-xs text-muted-foreground sm:inline">{day(asset.updated_at)}</span>
            </li>
          {/each}
        </ul>
      {/if}
    </section>
  </div>
</PageShell>
