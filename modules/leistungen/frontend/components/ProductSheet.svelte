<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import { customPayload, customValues } from '#core/api/customFields.ts';
  import { toast } from 'svelte-sonner';
  import { createProduct, updateProduct } from '../lib/api';
  import { BILLINGS } from '../lib/billing';
  import type { Product } from '../types';

  /**
   * Ein Produkt des Katalogs anlegen oder ändern (mit `product`). Gelöscht wird nicht - ein
   * Produkt, das es nicht mehr gibt, wird inaktiv; vergebene Leistungen behalten es.
   * Unten die Zusatzfelder (Core 1.3.4, `leistungen_products`).
   */
  interface Props {
    open: boolean;
    product?: Product | null;
    onsaved?: (product: Product) => void;
  }

  let { open = $bindable(), product = null, onsaved }: Props = $props();

  let draft = $state({ name: '', category: '', description: '', price: '', billing: 'one_time', template_url: '', active: true });
  let saving = $state(false);
  /** Die Zusatzfelder (`x_…`) - der Entwurf, den `<CustomFields editable>` füllt. */
  let custom = $state<Record<string, unknown>>({});

  $effect(() => {
    if (!open) return;
    const p = product;
    draft = {
      name: p?.name ?? '',
      category: p?.category ?? '',
      description: p?.description ?? '',
      price: p?.default_price ?? '',
      billing: p?.default_billing ?? 'one_time',
      template_url: p?.template_url ?? '',
      active: p?.active ?? true
    };
    custom = customValues(p);
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.name.trim()) return;
    saving = true;
    const row: Partial<Product> = {
      name: draft.name.trim(),
      category: draft.category.trim(),
      description: draft.description.trim(),
      default_price: draft.price.trim() ? draft.price.trim().replace(',', '.') : null,
      default_billing: draft.billing,
      template_url: draft.template_url.trim(),
      active: draft.active,
      ...(customPayload(custom, (product ?? {}) as Record<string, unknown>) as Partial<Product>)
    };
    try {
      const saved = product ? await updateProduct(product.id, row) : await createProduct(row);
      toast.success(product ? t('leistungen.products.saved') : t('leistungen.products.created', { number: formatNumber(saved.display_id) }));
      onsaved?.(saved);
      open = false;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>
        {product ? t('leistungen.products.edit') : t('leistungen.products.create')}
        {#if product}<RecordNumber value={product.display_id} class="text-sm font-normal" />{/if}
      </Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="space-y-1.5">
        <Label for="product-name">{t('leistungen.products.field.name')}</Label>
        <Input id="product-name" bind:value={draft.name} required />
      </div>
      <div class="space-y-1.5">
        <Label for="product-category">{t('leistungen.products.field.category')}</Label>
        <Input id="product-category" bind:value={draft.category} maxlength={80} />
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="product-price">{t('leistungen.products.field.price')}</Label>
          <Input id="product-price" bind:value={draft.price} inputmode="decimal" autocomplete="off" />
        </div>
        <div class="space-y-1.5">
          <Label for="product-billing">{t('leistungen.products.field.billing')}</Label>
          <select id="product-billing" class={selectClass} bind:value={draft.billing}>
            {#each BILLINGS as b (b.value)}<option value={b.value}>{t(b.labelKey)}</option>{/each}
          </select>
        </div>
      </div>
      <div class="space-y-1.5">
        <Label for="product-template" class="flex items-center gap-1">{t('leistungen.products.field.template')}<InfoHint text={t('leistungen.products.field.templateHint')} /></Label>
        <Input id="product-template" type="url" bind:value={draft.template_url} placeholder="https://" autocomplete="off" />
      </div>
      <div class="space-y-1.5">
        <Label for="product-description">{t('leistungen.products.field.description')}</Label>
        <Textarea id="product-description" rows={4} bind:value={draft.description} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="product-active" class="flex items-center gap-1">{t('leistungen.products.field.active')}<InfoHint text={t('leistungen.products.field.activeHint')} /></Label>
        <Switch id="product-active" bind:checked={draft.active} />
      </div>
      <CustomFields table="leistungen_products" editable bind:values={custom} />
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.name.trim()}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
