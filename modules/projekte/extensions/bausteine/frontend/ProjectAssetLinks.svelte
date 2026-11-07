<!--
  Die Bausteine eines Projekts in der Seitenleiste „Verbindungen“ (Platz `projekte.project.links`): je Bausteinart
  an einem Meilenstein eine Zeile mit Stand als Punkt und dem Namen als Link - auf den Baustein des Kunden oder,
  wenn er fehlt, auf die Seite zum Ausfüllen. Liest denselben Stand wie die Knöpfe an den Meilensteinen
  (`projectAssets`, eine Abfrage je Projekt). Ohne Bausteine am Projekt erscheint nichts.
-->
<script lang="ts">
  import { page } from '$app/state';
  import { Box } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LinkSection } from '#modules/projekte/public/index.ts';
  import { ensureProject, projectAssets } from './api.svelte';
  import { STATES, assetHref } from './logic';

  let { projectId }: { projectId: string } = $props();

  $effect(() => {
    void ensureProject(projectId);
  });

  let overview = $derived(projectAssets[projectId]);
  /** Eine Zeile je Art - steht sie an zwei Meilensteinen, ist es derselbe Baustein des Kunden. */
  let rows = $derived([...new Map((overview?.links ?? []).map((link) => [link.asset_type.id, link])).values()]);
</script>

{#if rows.length}
  <LinkSection title={t('projekte.bausteine.title')} icon={Box}>
    <ul class="space-y-1 text-sm">
      {#each rows as link (link.asset_type.id)}
        {@const label = t(STATES[link.state].labelKey)}
        <li class="flex min-w-0 items-center gap-2">
          <Hint text={label}>
            <span class="size-2 shrink-0 rounded-full {STATES[link.state].dot}" role="img" aria-label={label}></span>
          </Hint>
          {#if overview?.organization_id}
            <a
              href={assetHref({ assetId: link.asset?.id, typeId: link.asset_type.id, organizationId: overview.organization_id, projectId, from: page.url.pathname })}
              class="min-w-0 truncate hover:underline"
            >{link.asset_type.name}</a>
          {:else}
            <span class="min-w-0 truncate text-muted-foreground">{link.asset_type.name}</span>
          {/if}
        </li>
      {/each}
    </ul>
  </LinkSection>
{/if}
