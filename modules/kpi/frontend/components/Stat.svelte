<script lang="ts">
  /** Eine Kennzahl im Kasten - der Baustein des Core (`ui/stat`), damit sie überall gleich aussieht. */
  import { Stat } from '#core/design/ui/stat/index.ts';

  let { label, value }: { label: string; value: string } = $props();
</script>

<div class="rounded-md border bg-muted/40 p-3">
  <Stat {label} {value} />
</div>
