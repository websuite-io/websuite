<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { page } from '$app/state';
  import { db } from '#core/api/db.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Trophy, FilePlus2 } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import { scriptModes, activeMode } from '#modules/scripts/frontend/lib/scriptModes.ts';
  import Hint from '#core/design/Hint.svelte';
  import ScriptExportMenu from '#modules/scripts/frontend/components/ScriptExportMenu.svelte';
  import ScriptVersionImport from '#modules/scripts/frontend/components/ScriptVersionImport.svelte';
  import { loadProgress } from '#modules/scripts/frontend/lib/progressStore.ts';
  import { SECURE_SCORE } from '#modules/scripts/frontend/lib/chain.ts';
  import { requestHeaderEdit } from '#modules/scripts/frontend/lib/scriptHeader.ts';
  import { Pencil } from '@lucide/svelte';
  import RunCounter from '#modules/scripts/frontend/components/RunCounter.svelte';
  import { loadRunCount, runCounts } from '#modules/scripts/frontend/lib/scriptRunCount.ts';
  import { loadLearning } from '#modules/scripts/frontend/lib/scriptLearning.ts';
  import { accessOf, type AccessLevel } from '#core/api/shares.ts';
  import ShareDialog from '#core/platform/sharing/ShareDialog.svelte';
  import { Share2 } from '@lucide/svelte';

  let { children } = $props();

  interface ScriptHeader {
    title: string;
    description: string | null;
    mastery_achieved: boolean | null;
    master_practice_completed: boolean | null;
    current_version: string | null;
    kind?: 'phone' | 'video' | null;
    share_level?: string | null;
    owner_name?: string | null;
  }

  /** Was das Konto an diesem Skript darf - eigenes, geteilt zum Bearbeiten oder nur zum Lesen. */
  let access = $state<AccessLevel>('owner');
  let sharing = $state(false);

  let header = $state<ScriptHeader | null>(null);
  /** At least one leading passage is secure enough to start the chain. */
  let chainUnlocked = $state(false);
  /** Only there the title is something you can change. */
  let onEditPage = $derived(page.url.pathname.endsWith('/edit'));
  /** The panel for reading a new round out of Word, open or not. */
  let importing = $state(false);

  let scriptId = $derived(page.params.id);
  /** Auf der Übersicht steht am Handy die Liste der Modi, sonst „‹ Übersicht". */
  let onOverview = $derived(scriptId ? page.url.pathname === `/scripts/${scriptId}` : false);

  // Only the few fields the header and the switcher need. The pages still load
  // the script themselves; unifying that is a separate piece of work.
  async function loadHeader(id: string) {
    if (!$currentUser) return;

    const { data } = await db
      .from('scripts')
      .select(
        'title, description, mastery_achieved, master_practice_completed, current_version, kind, share_level, owner_name'
      )
      .eq('id', id)
      .eq('user_id', $currentUser.id)
      .maybeSingle();

    header = data ?? null;
    access = data ? accessOf(data) : 'owner';
    // Gemeistert und Meisterprüfung je Konto (`script_learning`), nicht vom Skript.
    if (header) header.master_practice_completed = (await loadLearning(id)).master_practice_completed;

    // The chain no longer waits for the whole script to be mastered - it
    // starts as soon as the first passage is safe, because the joins are what
    // it is for. A fork is no obstacle either: there the chain is the path.
    const { data: sectionRows } = await db
      .from('script_sections')
      .select('id, section_order')
      .eq('script_id', id)
      .order('section_order', { ascending: true });

    const first = sectionRows?.[0];
    if (!first) {
      chainUnlocked = false;
      return;
    }

    const progress = await loadProgress($currentUser.id, first.id);
    chainUnlocked = (progress?.reliability_score ?? 0) >= SECURE_SCORE;
  }

  // Runs on mount and whenever the script changes. `$currentUser` is read
  // synchronously inside loadHeader, so a late sign-in re-triggers this too.
  $effect(() => {
    const id = scriptId;
    if (id) void loadHeader(id);
    // Der Zähler „x von 100" - der Store hält ihn, damit er nach einem
    // Durchgang in einer der Übungen sofort mitspringt.
    if (id && $currentUser) void loadRunCount($currentUser.id, id);
  });

  let runCount = $derived(scriptId ? ($runCounts[scriptId] ?? 0) : 0);

  // Nur zum Lesen geteilt: kein Bearbeiten.
  let modes = $derived(
    scriptId
      ? scriptModes(scriptId, chainUnlocked, header?.kind ?? 'phone').filter((m) => access !== 'read' || m.id !== 'edit')
      : []
  );
  let activeId = $derived(scriptId ? activeMode(modes, scriptId, page.url.pathname) : null);
  /** Die Beschreibung steht auf der Übersicht und dort, wo man sie ändert. */
  let showDescription = $derived(onOverview || onEditPage);
</script>

<!--
  Wie jede App mit mehreren Seiten (`AppSidebarLayout`): links der Titel des
  Skripts, darunter die Modi, oben der Weg zurück zu allen Skripten. Ab `lg`,
  weil die Bedienleiste der Sprechübung darunter am unteren Rand klebt.
-->
<AppSidebarLayout
  title={header?.title ?? t('scripts.ui.skript')}
  back={{ label: t('scripts.ui.skripte'), href: '/scripts' }}
  groups={[{ items: modes }]}
  {activeId}
  breakpoint="lg"
>
  {#snippet heading()}
    <!-- Der Name hat die Zeile für sich und darf umbrechen; die Knöpfe stehen bei der Version. -->
    {#if onEditPage}
      <!-- Der eine Titel auf der Seite, und auf der Bearbeiten-Seite der, den man ändert. -->
      <button type="button" class="group block w-full text-left" onclick={requestHeaderEdit} title={t('scripts.ui.titelUndBeschreibungBearbeiten')}>
        <h1 class="line-clamp-2 text-2xl font-bold tracking-tight break-words">
          {header?.title ?? t('scripts.ui.skript')}
          <Pencil size={15} class="inline align-baseline text-muted-foreground opacity-50 transition-opacity group-hover:opacity-100" />
        </h1>
      </button>
    {:else}
      <h1 class="line-clamp-2 text-2xl font-bold tracking-tight break-words">{header?.title ?? t('scripts.ui.skript')}</h1>
    {/if}
  {/snippet}

  {#snippet meta()}
    <!-- Die Beschreibung gleich unter dem Namen, nicht über dem Inhalt der Seite. -->
    {#if showDescription}
      <div class="basis-full">
        {#if header?.description}
          {#if onEditPage}
            <button type="button" class="block text-left text-sm text-muted-foreground hover:text-foreground" onclick={requestHeaderEdit}>
              {header.description}
            </button>
          {:else}
            <p class="text-sm text-muted-foreground">{header.description}</p>
          {/if}
        {:else if onEditPage}
          <button
            type="button"
            class="block text-left text-sm italic text-muted-foreground/70 hover:text-foreground"
            onclick={requestHeaderEdit}
          >
            {t('scripts.ui.beschreibungHinzufuegen')}
          </button>
        {/if}
      </div>
    {/if}
    {#if header?.current_version}
      <!-- Welche Runde man gerade übt - in Word steht die Version auch beim Titel. -->
      <Badge variant="outline" class="font-mono text-xs">v{header.current_version}</Badge>
    {/if}
    {#if header?.master_practice_completed}
      <Badge variant="award" class="gap-1"><Trophy size={12} />{t('scripts.e.layout.masterBadge')}</Badge>
    {/if}
    {#if access !== 'owner' && header?.owner_name}
      <Badge variant="outline" class="text-xs">
        {t(access === 'read' ? 'sharing.sharedReadOnly' : 'sharing.sharedBy', { owner: header.owner_name })}
      </Badge>
    {/if}
    {#if scriptId}
      <div class="ml-auto flex items-center">
        {#if access === 'owner'}
          <Hint text={t('sharing.button')}>
            <Button
              variant="ghost"
              size="sm"
              class="h-7 px-1.5 text-muted-foreground"
              aria-label={t('sharing.button')}
              onclick={() => (sharing = true)}
            >
              <Share2 size={15} />
            </Button>
          </Hint>
        {/if}
        <ScriptExportMenu {scriptId} />
        {#if access !== 'read'}
        <Hint text={t('scripts.e.layout.importVersionHint')}>
          <Button
            variant="ghost"
            size="sm"
            class="h-7 px-1.5 text-muted-foreground"
            aria-label={t('scripts.ui.neueVersion')}
            aria-expanded={importing}
            onclick={() => (importing = !importing)}
          >
            <FilePlus2 size={15} />
          </Button>
        </Hint>
        {/if}
      </div>
    {/if}
    {#if sharing && scriptId}
      <ShareDialog table="scripts" id={scriptId} name={header?.title ?? ''} onClose={() => (sharing = false)} />
    {/if}
    <div class="basis-full pt-1"><RunCounter count={runCount} /></div>
  {/snippet}

  <div class="space-y-5">

    {#if importing && scriptId}
      <ScriptVersionImport {scriptId} onClose={() => (importing = false)} />
    {/if}

    {@render children()}
  </div>
</AppSidebarLayout>
