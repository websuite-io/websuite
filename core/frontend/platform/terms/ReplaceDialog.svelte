<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ReplacePlan } from './terms';

  /**
   * Die Vorschau zu „Ersetzen in allen Texten“: jeder betroffene Text vorher und nachher, alle
   * abgehakt. Übernommen wird erst mit dem Knopf - und nur, was abgehakt bleibt.
   */
  interface Props {
    from: string;
    to: string;
    plan: ReplacePlan[];
    busy?: boolean;
    onapply: (chosen: ReplacePlan[]) => void;
    oncancel: () => void;
  }

  let { from, to, plan, busy = false, onapply, oncancel }: Props = $props();

  // svelte-ignore state_referenced_locally
  let chosen = $state<Set<string>>(new Set(plan.map((step) => step.key)));
  let allChosen = $derived(chosen.size === plan.length);

  function toggle(key: string, on: boolean) {
    const next = new Set(chosen);
    if (on) next.add(key);
    else next.delete(key);
    chosen = next;
  }
</script>

<Dialog open onOpenChange={(open) => !open && !busy && oncancel()}>
  <DialogContent class="sm:max-w-2xl">
    <DialogHeader>
      <DialogTitle>{t('terms.replace.dialogTitle', { from, to })}</DialogTitle>
      <DialogDescription>
        {t(plan.length === 1 ? 'terms.replace.dialogText.one' : 'terms.replace.dialogText.other', { count: plan.length })}
      </DialogDescription>
    </DialogHeader>
    <label class="flex items-center gap-2 px-1.5 text-sm font-medium">
      <Checkbox
        checked={allChosen}
        indeterminate={!allChosen && chosen.size > 0}
        onCheckedChange={(v) => (chosen = v === true ? new Set(plan.map((step) => step.key)) : new Set())}
      />
      {t('terms.replace.all')}
    </label>
    <ul class="max-h-[50vh] divide-y overflow-y-auto rounded-md border bg-muted/40">
      {#each plan as step (step.key)}
        <li>
          <label class="flex cursor-pointer items-start gap-2 px-2 py-2 text-sm hover:bg-accent">
            <Checkbox class="mt-0.5" checked={chosen.has(step.key)} onCheckedChange={(v) => toggle(step.key, v === true)} />
            <span class="min-w-0 flex-1 space-y-0.5">
              <span class="block break-words text-muted-foreground line-through">{step.before}</span>
              <span class="block break-words">{step.after}</span>
              <span class="block truncate font-mono text-xs text-muted-foreground">{step.key}</span>
            </span>
          </label>
        </li>
      {/each}
    </ul>
    <DialogFooter class="gap-2">
      <Button variant="ghost" onclick={oncancel} disabled={busy}>{t('common.cancel')}</Button>
      <Button disabled={busy || chosen.size === 0} onclick={() => onapply(plan.filter((step) => chosen.has(step.key)))}>
        {t('terms.replace.apply', { count: chosen.size })}
      </Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
