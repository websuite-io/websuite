<script lang="ts">
  import type { AssetType } from './api.svelte';
  import AddAssetMenu from './AddAssetMenu.svelte';

  /**
   * „+ Baustein“ neben „Meilenstein hinzufügen“ in der Vorlage (Platz `projekte.template.items`): ein neuer
   * Meilenstein mit dem Namen der Art und ihr als Baustein (`ext['projekte.bausteine'] = { type }`). Nur Arten
   * aus dem Unternehmen der Vorlage (`companyId`).
   */
  let { companyId = '', onadd }: { companyId?: string; onadd: (item: Record<string, unknown>) => void } = $props();

  function pick(type: AssetType) {
    onadd({ title: type.name, offset_days: null, portal_visible: true, tasks: [], ext: { 'projekte.bausteine': { type: type.id } } });
  }
</script>

<AddAssetMenu {companyId} onpick={pick} />
