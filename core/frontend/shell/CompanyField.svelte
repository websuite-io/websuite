<script lang="ts">
  import { untrack } from 'svelte';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { companies } from './companies.svelte.ts';

  /**
   * „Unternehmen“ beim Anlegen (Core 1.3.5) - nur unter „Alle“, sonst gilt das gewählte und das Feld
   * fehlt. Vorgabe ist das Haupt-Unternehmen (zuletzt einzeln gewählt). Für Formulare des Core und
   * der Module: `<CompanyField bind:value={draft.company_id} />` und `company_id` mitschicken; leer
   * schickt nichts, dann entscheidet der Server genauso.
   */
  interface Props {
    value: string;
    id?: string;
  }

  let { value = $bindable(), id = 'company-field' }: Props = $props();

  $effect(() => companies.ensure());
  $effect(() => {
    if (companies.all && !untrack(() => value)) value = companies.home ?? companies.list[0]?.id ?? '';
  });

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

{#if companies.all}
  <div class="space-y-1.5">
    <Label for={id} class="inline-flex items-center gap-1.5">{t('companies.field')}<InfoHint text={t('companies.field.hint')} /></Label>
    <select {id} class={selectClass} bind:value>
      {#each companies.list as company (company.id)}
        <option value={company.id}>{company.name}</option>
      {/each}
    </select>
  </div>
{/if}
