<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Plus } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { RadioGroup, RadioGroupItem } from '#core/design/ui/radio-group/index.ts';
  import { loadGroups } from '#core/api/groups.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    accessGroups,
    accessMode,
    ADMINS,
    EVERYONE,
    setModuleGroups,
    type AccessMode,
    type ManagedModule,
    type ModuleOverview
  } from '#core/api/modules.ts';

  /**
   * Wer ein Modul sieht: alle, nur Administratoren oder bestimmte Gruppen (Administratoren immer).
   * Die Vorgabe kommt aus `module.json` (`access`, beim Server „nur Administratoren“). Gruppen aus
   * Libre Workspace, in denen sich noch niemand angemeldet hat, gibt es hier noch nicht - deshalb
   * lässt sich ein Name auch eintippen.
   */
  interface Props {
    module: ManagedModule;
    onClose: () => void;
    onSaved: (overview: ModuleOverview) => void;
  }

  let { module, onClose, onSaved }: Props = $props();

  let known = $state<string[]>([]);
  let mode = $state<AccessMode>(untrack(() => accessMode(module)));
  let chosen = $state<string[]>(untrack(() => module.groups.filter((g) => g !== EVERYONE && g !== ADMINS)));
  let typed = $state('');
  let busy = $state(false);

  const all = $derived([...new Set([...known, ...chosen])].sort((a, b) => a.localeCompare(b)));

  onMount(async () => {
    try {
      known = (await loadGroups()).groups.map((g) => g.name);
    } catch {
      // Ohne Liste bleibt das Eintippen.
    }
  });

  function toggle(name: string, on: boolean) {
    chosen = on ? [...new Set([...chosen, name])] : chosen.filter((g) => g !== name);
  }

  function addTyped(event: SubmitEvent) {
    event.preventDefault();
    const name = typed.trim();
    if (name) toggle(name, true);
    typed = '';
  }

  async function save() {
    busy = true;
    try {
      // „Bestimmte Gruppen“ ohne Gruppe hiesse „alle“ - dann lieber nichts ändern.
      const wanted = mode === 'groups' && !chosen.length ? 'admin' : mode;
      const result = await setModuleGroups(module.name, accessGroups(wanted, chosen, module.access ?? 'all'));
      toast.success(
        wanted === 'groups'
          ? t('modules.access.savedOnly', { name: module.label, groups: chosen.join(', ') })
          : t(wanted === 'admin' ? 'modules.access.savedAdmins' : 'modules.access.savedAll', { name: module.label })
      );
      onSaved(result);
    } catch (e) {
      toast.error(t('modules.notSaved'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      busy = false;
    }
  }
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
  <DialogContent class="sm:max-w-sm">
    <DialogHeader>
      <DialogTitle>{t('modules.access.title', { name: module.label })}</DialogTitle>
    </DialogHeader>

    <div class="space-y-4">
      <RadioGroup value={mode} onValueChange={(value) => (mode = value as AccessMode)} class="gap-2">
        {#snippet children()}
          {#each [['all', 'modules.access.modeAll'], ['admin', 'modules.access.modeAdmins'], ['groups', 'modules.access.modeGroups']] as [value, key] (value)}
            <div class="flex items-center gap-2">
              <RadioGroupItem {value} id={`access-${value}`} />
              <Label for={`access-${value}`} class="font-normal">{t(key)}</Label>
            </div>
          {/each}
        {/snippet}
      </RadioGroup>

      {#if mode === 'groups'}
        {#if all.length}
          <ul class="max-h-64 space-y-0.5 overflow-y-auto rounded-md border bg-muted/40 p-1.5" aria-label={t('modules.access.groups')}>
            {#each all as name (name)}
              <li>
                <label class="hover:bg-accent flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm">
                  <Checkbox checked={chosen.includes(name)} onCheckedChange={(v) => toggle(name, v === true)} />
                  {name}
                </label>
              </li>
            {/each}
          </ul>
        {/if}
        <form class="flex gap-2" onsubmit={addTyped}>
          <Input bind:value={typed} placeholder={t('modules.access.typePlaceholder')} aria-label={t('modules.access.typeLabel')} class="h-8" />
          <Button type="submit" variant="outline" size="sm" disabled={!typed.trim()}><Plus />{t('modules.access.add')}</Button>
        </form>
        {#if chosen.length}
          <p class="text-muted-foreground text-xs">{t('modules.access.only', { groups: chosen.join(', ') })}</p>
        {/if}
      {/if}
    </div>

    <DialogFooter>
      <Button variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
      <Button disabled={busy} onclick={save}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
