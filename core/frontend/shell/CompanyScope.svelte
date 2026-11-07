<script lang="ts">
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ALL, companyColor } from '#core/api/companies.ts';
  import { companies } from './companies.svelte.ts';

  /**
   * „Für alle · Für BIT-TAG · Für OpenMoto“ - für Einstellungen je Unternehmen (Core 1.3.5, Stufe 6,
   * `CompanySettings` am Server). Erst ab zwei Unternehmen; mit einem fehlt der Umschalter und es
   * gilt `''` (für alle). `value`: `''` für alle oder die Kennung eines Unternehmens. Vorgabe ist das
   * oben gewählte Unternehmen, unter „Alle“ „für alle“.
   *
   * `own`: die Unternehmen mit eigenen Werten - sie bekommen einen Punkt in ihrer Farbe.
   * `shared`: darf das Konto die Werte für alle ändern (gehört es zu allen)? Sonst fehlt der Eintrag.
   */
  interface Props {
    value: string;
    own?: string[];
    shared?: boolean;
    onchange?: (value: string) => void;
  }

  let { value = $bindable(), own = [], shared = true, onchange }: Props = $props();

  $effect(() => companies.ensure());

  let chosen = false;
  $effect(() => {
    if (chosen || !companies.several) return;
    chosen = true;
    const start = companies.active !== ALL ? companies.active : shared ? '' : (companies.list[0]?.id ?? '');
    if (start !== value) {
      value = start;
      onchange?.(start);
    }
  });

  function choose(next: string) {
    if (next === value) return;
    value = next;
    onchange?.(next);
  }
</script>

{#if companies.several}
  <div class="relative flex flex-wrap items-center gap-1" role="group" aria-label={t('companies.scope')}>
    <SelectionPill />
    {#if shared}
      <Hint text={t('companies.scope.allHint')}>
        <PillButton pressed={value === ''} onclick={() => choose('')}>{t('companies.scope.all')}</PillButton>
      </Hint>
    {/if}
    {#each companies.list as company (company.id)}
      <Hint text={own.includes(company.id) ? t('companies.scope.ownHint') : t('companies.scope.sharedHint')}>
        <PillButton pressed={value === company.id} onclick={() => choose(company.id)}>
          {#if own.includes(company.id)}
            <span class="size-2 rounded-full" style:background-color={companyColor(company.color)} aria-hidden="true"></span>
          {/if}
          {t('companies.scope.for', { name: company.name })}
        </PillButton>
      </Hint>
    {/each}
  </div>
{/if}
