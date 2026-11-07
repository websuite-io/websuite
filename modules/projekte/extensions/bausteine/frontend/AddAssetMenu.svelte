<script lang="ts">
  import { Box, Plus } from '@lucide/svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { buttonVariants } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTypes, type AssetType } from './api.svelte';

  /**
   * „+ Baustein“: ein Menü mit den Bausteinarten des Unternehmens (`companyId`, leer: alle sichtbaren). Die
   * Wahl geht an `onpick` - in der Vorlage und im Projekt entsteht daraus ein Meilenstein mit dem Namen der
   * Art und ihr als Baustein. Ohne Arten erscheint nichts.
   */
  let { companyId = '', onpick }: { companyId?: string; onpick: (type: AssetType) => void } = $props();

  let types = $state<AssetType[]>([]);
  $effect(() => {
    loadTypes()
      .then((rows) => (types = rows))
      .catch(() => (types = []));
  });
  let usable = $derived(types.filter((x) => !companyId || x.company_id === companyId));
</script>

{#if usable.length}
  <DropdownMenu.Root>
    <DropdownMenu.Trigger class={buttonVariants({ variant: 'outline', size: 'sm' })}>
      <Plus />{t('projekte.bausteine.add')}
    </DropdownMenu.Trigger>
    <DropdownMenu.Content align="start" class="w-60">
      {#each usable as type (type.id)}
        <DropdownMenu.Item onSelect={() => onpick(type)}><Box />{type.name}</DropdownMenu.Item>
      {/each}
    </DropdownMenu.Content>
  </DropdownMenu.Root>
{/if}
