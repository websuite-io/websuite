<script lang="ts">
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTypes, type AssetType } from './api.svelte';

  /**
   * Je Meilenstein einer Vorlage (Platz `projekte.template.milestone`) das Feld „Baustein“ - eine Art oder
   * keine. Steht in `ext['projekte.bausteine'] = { type }`; beim Anlegen eines Projekts aus der Vorlage hängt
   * sie am Meilenstein - und ist der Baustein beim Kunden schon fertig, ist der Meilenstein erreicht. Nur Arten
   * aus dem Unternehmen der Vorlage (`companyId`).
   */
  interface Props {
    ext: Record<string, unknown>;
    companyId?: string;
    index: number;
    onchange: (ext: Record<string, unknown>) => void;
  }
  let { ext, companyId = '', index, onchange }: Props = $props();

  const KEY = 'projekte.bausteine';
  let types = $state<AssetType[]>([]);
  $effect(() => {
    loadTypes()
      .then((rows) => (types = rows))
      .catch(() => (types = []));
  });

  let current = $derived(((ext[KEY] ?? {}) as { type?: string }).type ?? '');
  let usable = $derived(types.filter((x) => !companyId || x.company_id === companyId || x.id === current));

  function set(id: string) {
    const { [KEY]: _drop, ...rest } = ext;
    onchange(id ? { ...rest, [KEY]: { type: id } } : rest);
  }
</script>

{#if usable.length}
  <div class="space-y-1.5">
    <Label for="tpl-m-{index}-asset">{t('projekte.bausteine.template.field')}</Label>
    <select
      id="tpl-m-{index}-asset"
      class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
      value={current}
      onchange={(e) => set(e.currentTarget.value)}
    >
      <option value="">{t('projekte.bausteine.template.none')}</option>
      {#each usable as type (type.id)}<option value={type.id}>{type.name}</option>{/each}
    </select>
  </div>
{/if}
