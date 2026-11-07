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
   * Aufgaben aus CSV oder Excel (Projekt 0.9) - über den Import des Core (`ImportWizard`, Ziel
   * `projekte.tasks`, `backend/importing.py`): in Projekte, die es schon gibt, mit denselben Prüfungen
   * wie beim Anlegen von Hand (zuständig nur aus dem Team des Unternehmens).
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
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('projekte.import.title')}<InfoHint text={t('projekte.import.hint')} /></h1>
      {#if report && (report.counts.created || report.counts.updated)}
        <Button variant="outline" href="/projekte">{t('projekte.toList')}</Button>
      {/if}
    </div>
    {#if ready}<ImportWizard name="projekte.tasks" onfinished={(r) => (report = r)} />{/if}
  </div>
</PageShell>
