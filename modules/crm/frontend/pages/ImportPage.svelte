<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import ImportWizard from '#core/design/import/ImportWizard.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import type { ImportReport } from '#core/api/imports.ts';

  /**
   * Von Excel ins CRM (CRM 0.8): Organisationen und Ansprechpartner aus CSV, Excel oder vCard - über
   * den Import des Core (`ImportWizard`, Ziel `crm.organizations`, `backend/importing.py`).
   */
  let ready = $state(false);
  let report = $state<ImportReport | null>(null);

  onMount(async () => {
    ready = !!(await requireUser());
  });
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-end justify-between gap-2">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('crm.import.title')}<InfoHint text={t('crm.import.hint')} /></h1>
      {#if report && (report.counts.created || report.counts.updated)}
        <Button variant="outline" href="/crm?order=updated_at.desc">{t('crm.import.toList')}</Button>
      {/if}
    </div>
    {#if ready}<ImportWizard name="crm.organizations" onfinished={(r) => (report = r)} />{/if}
  </div>
</PageShell>
