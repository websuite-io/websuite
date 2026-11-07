<!-- Was zuletzt geschah - **Beispieldaten** (`lib/sample.ts`), bis die Module eine Chronik melden. -->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { ACTIVITY } from './sample';

  let {}: WidgetProps = $props();
</script>

<ScrollArea class="h-full">
  <ol class="relative space-y-3 pr-2 pl-4 before:absolute before:top-1.5 before:bottom-1.5 before:left-[3px] before:w-px before:bg-border">
    {#each ACTIVITY as item, i (i)}
      <li class="relative text-sm">
        <span class="absolute top-1.5 -left-4 size-[7px] rounded-full border border-background bg-muted-foreground/60"></span>
        <p class="leading-snug"><span class="font-medium">{item.who}</span> <span class="text-muted-foreground">{item.what}</span></p>
        <p class="text-xs text-muted-foreground/80">{item.when}</p>
      </li>
    {/each}
  </ol>
</ScrollArea>
