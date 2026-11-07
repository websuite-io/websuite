<!--
  Das Produkt eines Projekts in der Seitenleiste „Verbindungen“ (Platz `projekte.project.links`): Name und Nummer,
  als Link auf die Produkte in den Leistungen. Ohne Produkt (oder ohne Recht, es zu lesen) erscheint nichts.
-->
<script lang="ts">
  import { Package } from '@lucide/svelte';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { db } from '#core/api/db.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LinkSection } from '#modules/projekte/public/index.ts';

  let { project }: { project: { product_id: string | null } } = $props();

  let product = $state<{ id: string; name: string; display_id: string } | null>(null);

  $effect(() => {
    const id = project.product_id;
    product = null;
    if (!id) return;
    db.from('leistungen_products').select('id,name,display_id').eq('id', id).maybeSingle()
      .then((result) => {
        if (id === project.product_id) product = (result.data as typeof product) ?? null;
      })
      .catch(() => (product = null));
  });
</script>

{#if product}
  <LinkSection title={t('projekte.leistungen.product')} icon={Package}>
    <div class="flex min-w-0 items-center gap-2 text-sm">
      <a href="/leistungen/produkte" class="min-w-0 truncate hover:underline">{product.name}</a>
      <RecordNumber value={product.display_id} copy={false} class="shrink-0 text-xs" />
    </div>
  </LinkSection>
{/if}
