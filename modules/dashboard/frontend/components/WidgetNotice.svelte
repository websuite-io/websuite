<!--
  Ein Zustand im Inhalt eines Widgets - für alle gleich (Dashboard 0.4): lädt, leer, fehlt etwas,
  Fehler. Ein Symbol, ein kurzer Satz, wo nötig ein Knopf dorthin, wo es sich beheben lässt (eine
  Verbindung, eine Freigabe, die Einstellungen des Widgets). Was der Satz meint, steht im Tooltip.

  Für die Widgets des Dashboards und seiner Erweiterungen (`#modules/dashboard/public/index.ts`).
-->
<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { CircleSlash, Inbox, Plug, TriangleAlert } from '@lucide/svelte';

  interface Props {
    kind: 'loading' | 'empty' | 'setup' | 'error';
    text?: string;
    /** Mehr im Tooltip - etwa die Meldung des Servers. */
    detail?: string;
    action?: { label: string; href?: string; onclick?: () => void };
  }

  let { kind, text = '', detail = '', action }: Props = $props();
  const Icon = $derived({ loading: Inbox, empty: Inbox, setup: Plug, error: TriangleAlert }[kind] ?? CircleSlash);
</script>

{#if kind === 'loading'}
  <div class="space-y-2 pt-1" aria-busy="true" aria-label={text || undefined}>
    <Skeleton class="h-5 w-2/3" />
    <Skeleton class="h-4 w-1/2" />
  </div>
{:else}
  <div
    class="flex h-full min-h-16 flex-col items-center justify-center gap-1.5 text-center text-sm text-muted-foreground"
    role={kind === 'error' ? 'alert' : 'status'}
  >
    <Icon class="size-5 shrink-0 {kind === 'error' ? 'text-destructive' : ''}" aria-hidden="true" />
    <p class="line-clamp-3 max-w-prose" title={detail || undefined}>{text}</p>
    {#if action}
      <Button size="sm" variant="outline" class="pointer-events-auto" href={action.href} onclick={action.onclick}>{action.label}</Button>
    {/if}
  </div>
{/if}
