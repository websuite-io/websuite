<!--
  Aktivität: was dieses Konto zuletzt in den Modulen getan hat - echte Einträge aus dem
  Ereignisspeicher (`/api/dashboard/zahlen/activity`), nur die eigenen, höchstens 30 Tage zurück.
-->
<script lang="ts">
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { loadActivity, relativeTime, type ActivityItem } from './zahlen';

  let { report }: WidgetProps = $props();

  let items = $state<ActivityItem[] | null>(null);
  let error = $state('');
  let now = $state(new Date());

  async function refresh() {
    try {
      items = await loadActivity(20);
      error = '';
      now = new Date();
      report(null);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.zahlen.activity.failed') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 60_000);
    return () => clearInterval(timer);
  });
</script>

{#if error}
  <WidgetNotice kind="error" text={t('dashboard.zahlen.activity.failed')} detail={error} />
{:else if !items}
  <WidgetNotice kind="loading" text={t('dashboard.zahlen.activity.loading')} />
{:else if items.length === 0}
  <WidgetNotice kind="empty" text={t('dashboard.zahlen.activity.empty')} />
{:else}
  <ScrollArea class="h-full">
    <ol class="relative space-y-3 pr-2 pl-4 before:absolute before:top-1.5 before:bottom-1.5 before:left-[3px] before:w-px before:bg-border">
      {#each items as item, i (i)}
        <li class="relative text-sm">
          <span class="absolute top-1.5 -left-4 size-[7px] rounded-full border border-background bg-muted-foreground/60" aria-hidden="true"></span>
          <p class="leading-snug">
            <span class="font-medium">{t(item.label)}</span>
            {#if item.title}<span class="text-muted-foreground">· {item.title}</span>{/if}
          </p>
          <p class="text-xs text-muted-foreground/80"><time datetime={item.at}>{relativeTime(item.at, now, language.locale)}</time></p>
        </li>
      {/each}
    </ol>
  </ScrollArea>
{/if}
