<script lang="ts">
  import { Package } from '@lucide/svelte';
  import { appIconUrl } from '../lib/api';

  /**
   * Das Symbol einer App von Libre Workspace - geholt über die Erweiterung
   * (`/apps/<id>/icon/`), weil modulstack.app das Portal nicht erreicht. Fehlt es,
   * steht ein Ersatzsymbol da.
   */
  let {
    appId,
    class: className = 'size-8 rounded-md',
    fallback = Package
  }: { appId: string | null | undefined; class?: string; fallback?: typeof Package } = $props();

  let broken = $state(false);
  const Fallback = $derived(fallback);
</script>

{#if appId && !broken}
  <img src={appIconUrl(appId)} alt="" class="shrink-0 object-contain {className}" loading="lazy" onerror={() => (broken = true)} />
{:else}
  <span class="flex shrink-0 items-center justify-center bg-muted {className}"><Fallback class="size-[55%]" /></span>
{/if}
