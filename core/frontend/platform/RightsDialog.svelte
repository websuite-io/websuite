<script lang="ts">
  import { untrack } from 'svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { rightLabel, type RightInfo } from '#core/api/groups.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Rechte einer Gruppe oder eines Kontos ankreuzen (`registry/rights.py`). Welche es gibt,
   * melden die Module an; ihre Beschriftung steht in deren Texten (`<modul>.rights.<rest>`).
   */
  interface Props {
    name: string;
    catalog: RightInfo[];
    rights: string[];
    busy: boolean;
    onSave: (rights: string[]) => void;
    onClose: () => void;
  }

  let { name, catalog, rights, busy, onSave, onClose }: Props = $props();
  let chosen = $state<string[]>(untrack(() => [...rights]));

  const toggle = (right: string, on: boolean) =>
    (chosen = on ? [...new Set([...chosen, right])] : chosen.filter((r) => r !== right));
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('groups.rights.title', { name })}</DialogTitle>
    </DialogHeader>
    {#if catalog.length === 0}
      <p class="text-sm text-muted-foreground">{t('groups.rights.none')}</p>
    {:else}
      <ul class="max-h-72 space-y-0.5 overflow-y-auto rounded-md border bg-muted/40 p-1.5">
        {#each catalog as right (right.name)}
          <li>
            <label class="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm hover:bg-accent">
              <Checkbox checked={chosen.includes(right.name)} onCheckedChange={(v) => toggle(right.name, v === true)} />
              {t(rightLabel(right.name))}
            </label>
          </li>
        {/each}
      </ul>
    {/if}
    <DialogFooter>
      <Button variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
      <Button disabled={busy || catalog.length === 0} onclick={() => onSave(chosen)}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
