<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { addMilestoneWithAsset, projectAssets, refreshProject, type AssetType } from './api.svelte';
  import AddAssetMenu from './AddAssetMenu.svelte';

  /**
   * „+ Baustein“ neben „Neuer Meilenstein“ im Projekt (Platz `projekte.milestones.add`): legt einen
   * Meilenstein mit dem Namen der Art an, die Art als sein Baustein - ist er beim Kunden schon fertig, ist der
   * Meilenstein gleich erreicht. Lädt beim Öffnen der Seite den Stand frisch (etwa nach dem Ausfüllen).
   */
  let { projectId, position, onchange }: { projectId: string; position: number; onchange?: () => void } = $props();

  $effect(() => {
    void refreshProject(projectId);
  });

  async function add(type: AssetType) {
    try {
      await addMilestoneWithAsset(projectId, type, position);
      await refreshProject(projectId);
      onchange?.();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<AddAssetMenu companyId={projectAssets[projectId]?.company_id ?? ''} onpick={add} />
