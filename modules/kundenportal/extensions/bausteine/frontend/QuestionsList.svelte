<!-- Freigegebene Bausteine als Liste - auf der Übersicht (die wartenden) und auf der Seite „Fragen für Sie“ (alle). -->
<script lang="ts">
  import { ChevronRight } from '@lucide/svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import type { QuestionsItem } from './api';

  let { items }: { items: QuestionsItem[] } = $props();

  const day = (iso: string) => new Date(iso).toLocaleDateString(language.locale);
</script>

{#if items.length === 0}
  <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.bausteine.empty')}</div>
{:else}
  <ul class="divide-y overflow-hidden rounded-lg border bg-card">
    {#each items as item (item.id)}
      <li>
        <a href="/kundenportal/fragen/{item.id}" class="flex items-center gap-3 p-4 transition-colors hover:bg-muted/40">
          <div class="min-w-0 flex-1">
            <div class="line-clamp-2 font-medium sm:truncate">{item.name}</div>
            <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
              <span class="flex items-center gap-1.5">
                <span class="size-2 shrink-0 rounded-full {item.state === 'waiting' ? 'bg-warning' : 'bg-success'}" aria-hidden="true"></span>
                {item.state === 'waiting' ? t('kundenportal.bausteine.state.waiting') : t('kundenportal.bausteine.state.sentOn', { date: day(item.sent_at ?? item.released_at) })}
              </span>
              {#if item.progress.total}<span class="tabular-nums">· {t('kundenportal.bausteine.progress', item.progress)}</span>{/if}
            </div>
          </div>
          <ChevronRight size={16} class="shrink-0 text-muted-foreground" />
        </a>
      </li>
    {/each}
  </ul>
{/if}
