<script lang="ts">
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadOrganizationAttributions } from '../lib/api';
  import type { Attribution } from '../types';
  import Contributions from '#core/shell/Contributions.svelte';
  import { canAnalyze } from '../lib/rights';

  /**
   * Beitrag zur Organisationsseite im CRM (Platz `crm.organization`): woher die Organisation kam -
   * ihre Einsendungen (seit CRM 0.7 hängt die Herkunft an ihr), gleich welche Person schrieb. Die
   * erste ist der erste Kontakt; darunter, wer danach schrieb. Darunter der Platz `kampagnen.organization` für
   * Erweiterungen, etwa den Weg über die Seiten (`kampagnen.umami`).
   */
  let { organizationId }: { organizationId: string } = $props();

  let rows = $state<Attribution[]>([]);

  $effect(() => {
    const id = organizationId;
    // Ohne Recht nichts laden - der Server sagte ohnehin nein.
    if (!$canAnalyze) {
      rows = [];
      return;
    }
    loadOrganizationAttributions(id)
      .then((result) => (rows = result))
      .catch(() => (rows = []));
  });

  const CLICK_IDS = ['gclid', 'fbclid', 'li_fat_id', 'msclkid'] as const;

  function details(row: Attribution): [string, string][] {
    const pairs: [string, string][] = [
      [t('kampagnen.field.source'), row.utm_source],
      [t('kampagnen.field.medium'), row.utm_medium],
      [t('kampagnen.field.campaign'), row.utm_campaign],
      [t('kampagnen.field.content'), row.utm_content],
      [t('kampagnen.field.term'), row.utm_term],
      [t('kampagnen.field.form'), row.form_name],
      [t('kampagnen.field.landingPage'), row.landing_page]
    ];
    const clicks = [...CLICK_IDS.filter((k) => row[k]), ...Object.keys(row.click_ids ?? {})];
    if (clicks.length) pairs.push([t('kampagnen.field.clickIds'), clicks.join(', ')]);
    return pairs.filter(([, value]) => value);
  }

  function heading(row: Attribution, index: number): string {
    if (index === 0) return t('kampagnen.lead.first');
    return row.new_lead ? t('kampagnen.organization.another') : t('kampagnen.lead.again');
  }

  const person = (row: Attribution) => [row.contact_first_name, row.contact_last_name].filter(Boolean).join(' ');
</script>

{#if rows.length}
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h3 class="text-sm font-medium">{t('kampagnen.lead.title')}</h3>
    {#each rows as row, index (row.id)}
      <div class="space-y-1.5">
        <p class="text-sm font-medium">
          {heading(row, index)}
          <span class="font-normal text-muted-foreground">
            {#if person(row)}· {person(row)}{/if}
            · {new Date(row.created_at).toLocaleString(language.locale)}
          </span>
        </p>
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          {#each details(row) as [label, value] (label)}
            <dt class="text-muted-foreground">{label}</dt>
            <dd class="min-w-0 break-words">{value}</dd>
          {/each}
        </dl>
      </div>
    {/each}
  </div>
  <!-- Was Erweiterungen an der Organisation zeigen, etwa den Weg über die Seiten (`kampagnen.umami`). -->
  <Contributions name="kampagnen.organization" props={{ organizationId }} />
{/if}
