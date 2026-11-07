<script lang="ts">
  import { FileText, Paperclip, Video } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import KindBadge from './KindBadge.svelte';
  import type { Conversation } from './api';

  /**
   * Gespräche als Liste: Art (Punkt und Name), Datum, Kurztext und welche Dateien es hat. Ein Klick
   * öffnet das Gespräch. `showOrganization` auf der Seite aller Gespräche.
   */
  let { items, showOrganization = false, query = '' }: { items: Conversation[]; showOrganization?: boolean; query?: string } = $props();

  function when(iso: string) {
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  }
</script>

<ul class="divide-y">
  {#each items as item (item.id)}
    {@const videos = item.files.filter((f) => f.kind !== 'transcript').length}
    {@const transcripts = item.files.filter((f) => f.kind === 'transcript').length}
    <li>
      <a href="/crm/gespraeche/{item.id}{query ? `?q=${encodeURIComponent(query)}` : ''}" class="flex flex-col gap-1 py-3 hover:bg-muted/40 sm:px-2">
        <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
          <KindBadge label={item.kind_label} tone={item.tone} />
          <span class="text-sm">{when(item.occurred_at)}</span>
          {#if item.duration_minutes}<span class="text-xs text-muted-foreground">{t('crm.gespraeche.minutes', { count: item.duration_minutes })}</span>{/if}
          {#if showOrganization}<span class="text-sm font-medium">{item.organization_name}</span>{/if}
          <span class="ml-auto flex items-center gap-2 text-muted-foreground">
            {#if transcripts}
              <Hint text={t('crm.gespraeche.files.transcripts', { count: transcripts })}><FileText size={14} aria-label={t('crm.gespraeche.files.transcripts', { count: transcripts })} /></Hint>
            {/if}
            {#if videos}
              <Hint text={t('crm.gespraeche.files.recordings', { count: videos })}><Video size={14} aria-label={t('crm.gespraeche.files.recordings', { count: videos })} /></Hint>
            {/if}
            {#if !transcripts && !videos && item.files.length}<Paperclip size={14} />{/if}
          </span>
        </div>
        {#if item.match}
          <p class="line-clamp-2 text-sm text-muted-foreground">{item.match}</p>
        {:else if item.outcome || item.snippet}
          <p class="line-clamp-2 text-sm text-muted-foreground">{item.outcome || item.snippet}</p>
        {/if}
      </a>
    </li>
  {/each}
</ul>
