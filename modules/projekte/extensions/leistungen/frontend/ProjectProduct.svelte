<!--
  Beitrag zum Formular eines neuen Projekts (Platz `projekte.project.product`): ein Produkt aus den
  Leistungen, oder keines. Die Wahl geht nach `values.product_id`; das Formular speichert sie, und
  die Nummer des Produkts steht dann in der Projektnummer. Ohne aktive Produkte erscheint nichts.
  Seit Projekt 0.9 auch an einer Vorlage (Platz `projekte.template.product`, `kind="template"`): ein
  neues Projekt mit diesem Produkt bekommt die Vorlage vorgeschlagen.
-->
<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { db } from '#core/api/db.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  interface ProductChoice {
    id: string;
    name: string;
    display_id: string;
  }

  let { values, kind = 'project' }: { values: { product_id: string }; kind?: 'project' | 'template' } = $props();
  const id = $derived(`${kind}-product`);

  let products = $state<ProductChoice[]>([]);

  async function load(): Promise<ProductChoice[]> {
    const result = await db.from('leistungen_products').select('id,name,display_id').eq('active', true).order('name');
    return result.error ? [] : ((result.data as ProductChoice[]) ?? []);
  }

  $effect(() => {
    load()
      .then((rows) => (products = rows))
      .catch(() => (products = []));
  });
</script>

{#if products.length}
  <div class="space-y-1.5">
    <Label for={id} class="flex items-center gap-1">{t('projekte.leistungen.product')}<InfoHint text={kind === 'template' ? t('projekte.leistungen.templateHint') : t('projekte.leistungen.productHint')} /></Label>
    <select
      {id}
      class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
      value={values.product_id}
      onchange={(event) => (values.product_id = event.currentTarget.value)}
    >
      <option value="">{t('projekte.leistungen.none')}</option>
      {#each products as product (product.id)}
        <!-- Die Nummer hinten, klein geht in einer Auswahl nicht. -->
        <option value={product.id}>{product.name} · {formatNumber(product.display_id)}</option>
      {/each}
    </select>
  </div>
{/if}
