<script lang="ts">
  import type { StoreTaskState } from '#core/shell/store.ts';

  /**
   * Ein Balken für eine Installation: wartet (ruhig), läuft (wandernder
   * Abschnitt - eine Prozentzahl liefert der Server nicht), fertig (grün),
   * gescheitert (rot).
   */
  let { status, class: klass = '' }: { status: StoreTaskState['status']; class?: string } = $props();
</script>

<div
  class="relative h-1.5 overflow-hidden rounded-full bg-muted {klass}"
  role="progressbar"
  aria-label={status === 'done' ? 'fertig' : status === 'failed' ? 'gescheitert' : status === 'queued' ? 'wartet' : 'läuft'}
>
  {#if status === 'done'}
    <div class="absolute inset-0 bg-success"></div>
  {:else if status === 'failed'}
    <div class="absolute inset-0 bg-destructive"></div>
  {:else if status === 'queued'}
    <div class="absolute inset-y-0 left-0 w-1/6 animate-pulse rounded-full bg-primary/50"></div>
  {:else}
    <div class="wander absolute inset-y-0 w-1/3 rounded-full bg-primary"></div>
  {/if}
</div>

<style>
  .wander {
    animation: wander 1.4s ease-in-out infinite;
  }
  @keyframes wander {
    0% {
      left: -33%;
    }
    100% {
      left: 100%;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .wander {
      animation: none;
      left: 0;
      width: 100%;
      opacity: 0.6;
    }
  }
</style>
