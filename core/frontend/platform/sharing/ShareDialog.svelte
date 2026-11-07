<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import * as Select from '#core/design/ui/select/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadShares, saveShares, type ShareEntry, type ShareLevel } from '#core/api/shares.ts';

  /**
   * Teilen mit Gruppen (Core 1.3.8): eine Zeile einer teilbaren Tabelle für Gruppen freigeben -
   * lesen oder bearbeiten. Je Gruppe eine Auswahl „Nicht geteilt / Lesen / Bearbeiten“; der Server
   * bietet nur die Gruppen an, in denen der Besitzer ist (Administratoren: alle).
   */
  interface Props {
    table: string;
    id: string;
    name: string;
    onClose: () => void;
    onSaved?: (shares: ShareEntry[]) => void;
  }

  let { table, id, name, onClose, onSaved }: Props = $props();

  type Choice = 'none' | ShareLevel;
  let groups = $state<string[]>([]);
  let choice = $state<Record<string, Choice>>({});
  let loaded = $state(false);
  let busy = $state(false);
  let content = $state<HTMLElement | null>(null);

  /**
   * Wer den Dialog öffnete (meist der Knopf „Teilen“) - dorthin geht der Fokus zurück, wenn er zugeht.
   * Die Seite hängt den Dialog beim Schließen aus, also bringt `bits-ui` ihn nicht selbst zurück.
   */
  const opener = typeof document === 'undefined' ? null : (document.activeElement as HTMLElement | null);
  onDestroy(() => {
    setTimeout(() => {
      if (opener?.isConnected && document.activeElement === document.body) opener.focus();
    }, 0);
  });

  /** Den Dialog selbst fokussieren, nicht das ⓘ im Titel - sonst ginge dessen Tooltip von selbst auf. */
  function focusDialog(event: Event) {
    event.preventDefault();
    content?.focus();
  }

  onMount(async () => {
    try {
      const current = await loadShares(table, id);
      const all = [...new Set([...current.groups, ...current.shares.map((s) => s.group)])];
      groups = all.sort((a, b) => a.localeCompare(b));
      choice = Object.fromEntries(groups.map((g) => [g, current.shares.find((s) => s.group === g)?.level ?? 'none']));
      loaded = true;
    } catch (e) {
      toast.error(t('sharing.loadFailed'), { description: e instanceof Error ? e.message : String(e) });
      onClose();
    }
  });

  const labels: Record<Choice, string> = {
    none: 'sharing.none',
    read: 'sharing.read',
    write: 'sharing.write'
  };

  async function save() {
    busy = true;
    try {
      const shares = groups
        .filter((g) => choice[g] && choice[g] !== 'none')
        .map((g) => ({ group: g, level: choice[g] as ShareLevel }));
      const result = await saveShares(table, id, shares);
      toast.success(t('sharing.saved'));
      onSaved?.(result.shares);
      onClose();
    } catch (e) {
      toast.error(t('sharing.notSaved'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      busy = false;
    }
  }
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
  <DialogContent bind:ref={content} class="sm:max-w-md" onOpenAutoFocus={focusDialog}>
    <DialogHeader>
      <DialogTitle class="flex items-center gap-1.5">
        {t('sharing.title', { name })}
        <InfoHint text={t('sharing.hint')} />
      </DialogTitle>
    </DialogHeader>

    {#if loaded}
      {#if groups.length === 0}
        <p class="text-muted-foreground text-sm">{t('sharing.noGroups')}</p>
      {:else}
        <ul class="space-y-2" aria-label={t('sharing.groups')}>
          {#each groups as group (group)}
            <li class="flex items-center justify-between gap-2">
              <span class="min-w-0 truncate text-sm">{group}</span>
              <Select.Root
                type="single"
                value={choice[group]}
                onValueChange={(value) => (choice = { ...choice, [group]: value as Choice })}
              >
                <Select.Trigger class="h-8 w-36" aria-label={t('sharing.level', { group })}>
                  {t(labels[choice[group] ?? 'none'])}
                </Select.Trigger>
                <Select.Content>
                  {#each ['none', 'read', 'write'] as const as value (value)}
                    <Select.Item {value} label={t(labels[value])}>{t(labels[value])}</Select.Item>
                  {/each}
                </Select.Content>
              </Select.Root>
            </li>
          {/each}
        </ul>
      {/if}
    {/if}

    <DialogFooter>
      <Button variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
      <Button disabled={busy || !loaded || groups.length === 0} onclick={save}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
