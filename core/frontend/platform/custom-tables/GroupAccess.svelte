<script lang="ts">
  import { untrack } from 'svelte';
  import { Plus } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { accessModeOf, groupsFor, type AccessMode, ADMINS, EVERYONE } from '#core/api/customTables.ts';

  /**
   * Wer darf - alle, nur Administratoren oder bestimmte Gruppen (wie die Freigabe eines Moduls,
   * `ModuleAccessDialog`). Gruppen aus Libre Workspace, in denen sich noch niemand angemeldet hat,
   * gibt es hier noch nicht - deshalb lässt sich ein Name auch eintippen.
   */
  interface Props {
    id: string;
    /** `['*']`, `['@admin']` oder Gruppennamen - wird hier geschrieben. */
    groups: string[];
    /** Die bekannten Gruppen (`/api/groups`). */
    known: string[];
  }

  let { id, groups = $bindable(), known }: Props = $props();

  let mode = $state<AccessMode>(untrack(() => accessModeOf(groups)));
  let chosen = $state<string[]>(untrack(() => groups.filter((g) => g !== EVERYONE && g !== ADMINS)));
  let typed = $state('');

  const all = $derived([...new Set([...known, ...chosen])].sort((a, b) => a.localeCompare(b)));

  $effect(() => {
    const next = groupsFor(mode, chosen);
    if (untrack(() => groups.join('\u0000')) !== next.join('\u0000')) groups = next;
  });

  function toggle(name: string, on: boolean) {
    chosen = on ? [...new Set([...chosen, name])] : chosen.filter((g) => g !== name);
  }

  function add() {
    const name = typed.trim();
    if (name) toggle(name, true);
    typed = '';
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<div class="space-y-2">
  <select {id} class={selectClass} bind:value={mode}>
    <option value="all">{t('customTables.access.all')}</option>
    <option value="admin">{t('customTables.access.admin')}</option>
    <option value="groups">{t('customTables.access.groups')}</option>
  </select>
  {#if mode === 'groups'}
    {#if all.length}
      <ul class="max-h-48 space-y-0.5 overflow-y-auto rounded-md border bg-muted/40 p-1.5">
        {#each all as name (name)}
          <li>
            <label class="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm hover:bg-accent">
              <Checkbox checked={chosen.includes(name)} onCheckedChange={(v) => toggle(name, v === true)} />
              {name}
            </label>
          </li>
        {/each}
      </ul>
    {/if}
    <div class="flex gap-2">
      <Input
        bind:value={typed}
        placeholder={t('customTables.access.typePlaceholder')}
        aria-label={t('customTables.access.typePlaceholder')}
        maxlength={150}
        class="h-8"
        onkeydown={(e: KeyboardEvent) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            add();
          }
        }}
      />
      <Button type="button" variant="outline" size="sm" disabled={!typed.trim()} onclick={add}><Plus />{t('customTables.access.add')}</Button>
    </div>
  {/if}
</div>
