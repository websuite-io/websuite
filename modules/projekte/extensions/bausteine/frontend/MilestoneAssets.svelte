<script lang="ts">
  import { page } from '$app/state';
  import { CircleCheck, PencilLine } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { buttonVariants } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ensureProject, projectAssets } from './api.svelte';
  import { STATES, assetHref } from './logic';

  /**
   * Der Baustein eines Meilensteins (Platz `projekte.milestone`), deutlich als Knopf: „Marketing-Thesis
   * ausfüllen“ (fehlt beim Kunden - öffnet die Ausfüllseite, der Baustein entsteht beim ersten Speichern),
   * „Marketing-Thesis vorhanden“ (fertig - öffnet ihn), sonst „– Entwurf“ oder „– zu prüfen“. Ist er fertig,
   * ist der Meilenstein erreicht. Bei 390 px steht er unter dem Titel, ab `sm` daneben. Ohne Kunden am
   * Projekt gibt es nichts auszufüllen - dann nur der Name.
   */
  let { milestone, projectId }: { milestone: { id: string }; projectId: string } = $props();

  $effect(() => {
    void ensureProject(projectId);
  });

  let overview = $derived(projectAssets[projectId]);
  let link = $derived(overview?.links.find((l) => l.milestone_id === milestone.id));
  let organizationId = $derived(overview?.organization_id ?? null);

  const LABELS = {
    missing: 'projekte.bausteine.milestone.fill',
    draft: 'projekte.bausteine.milestone.draft',
    stale: 'projekte.bausteine.milestone.stale',
    ready: 'projekte.bausteine.milestone.ready'
  } as const;
</script>

{#if link}
  <div class="order-last flex min-w-0 basis-full pl-6 sm:order-none sm:basis-auto sm:pl-0">
    {#if organizationId}
      <a
        href={assetHref({ assetId: link.asset?.id, typeId: link.asset_type.id, organizationId, projectId, from: page.url.pathname })}
        class="{buttonVariants({ variant: link.state === 'missing' ? 'outline' : 'ghost', size: 'xs' })} max-w-full min-w-0 sm:max-w-64"
      >
        {#if link.state === 'missing'}
          <PencilLine />
        {:else if link.state === 'ready'}
          <CircleCheck class="text-success" />
        {:else}
          <span class="size-2 shrink-0 rounded-full {STATES[link.state].dot}"></span>
        {/if}
        <span class="truncate">{t(LABELS[link.state], { name: link.asset_type.name })}</span>
      </a>
    {:else}
      <Hint text={t('projekte.bausteine.milestone.noCustomer')}>
        <span class="truncate px-2.5 text-xs text-muted-foreground">{link.asset_type.name}</span>
      </Hint>
    {/if}
  </div>
{/if}
