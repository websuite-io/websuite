<script lang="ts">
  import { toneClass } from './logic';

  /** Die Art eines Gesprächs: Punkt in ihrer Farbe (nur Tokens) und Name. */
  let { label, tone = 1 }: { label: string; tone?: number } = $props();
</script>

<span class="inline-flex items-center gap-1.5 rounded-4xl border px-2 py-0.5 text-xs font-medium whitespace-nowrap">
  <span class="size-2 shrink-0 rounded-full {toneClass(tone)}" aria-hidden="true"></span>{label}
</span>
