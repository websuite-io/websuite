<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Pencil, Plus, Trash2 } from '@lucide/svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { companies as companiesState } from '#core/shell/companies.svelte.ts';
  import { companyColor, deleteCompany, loadAllCompanies, type CompaniesAdmin, type CompanyInfo } from '#core/api/companies.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import CompanySheet from './CompanySheet.svelte';

  /**
   * Einstellungen → Unternehmen (Core 1.3.5, nur Administratoren): die Unternehmen - anlegen,
   * bearbeiten (Sheet: Name, Kurzzeichen, Farbe, Portal-Adresse, Absender, wer dazugehört), löschen
   * (nur ohne Daten, nie das letzte). Gilt sofort, ohne Speichern-Knopf der Seite.
   */
  let admin = $state<CompaniesAdmin | null>(null);
  let error = $state('');
  let sheetOpen = $state(false);
  let editing = $state<CompanyInfo | null>(null);

  onMount(reload);

  async function reload() {
    try {
      admin = await loadAllCompanies();
      error = '';
      void companiesState.reload();
    } catch (e) {
      error = (e as Error).message;
    }
  }

  function open(company: CompanyInfo | null) {
    editing = company;
    sheetOpen = true;
  }

  async function remove(company: CompanyInfo) {
    const confirmed = await confirmAction({
      title: t('companies.delete'),
      description: t('companies.deleteConfirm', { name: company.name }),
      confirmLabel: t('companies.delete'),
      destructive: true
    });
    if (!confirmed) return;
    try {
      await deleteCompany(company.id);
      toast.success(t('companies.deleted', { name: company.name }));
      await reload();
    } catch (e) {
      toast.error(t('companies.notDeleted'), { description: (e as Error).message });
    }
  }

  function meta(company: CompanyInfo): string {
    const count = company.members?.length ?? 0;
    const parts: string[] = [];
    if (company.groups?.includes('*')) parts.push(t('companies.everyone'));
    else {
      if (count) parts.push(t(count === 1 ? 'companies.memberCount.one' : 'companies.memberCount.other', { count }));
      if (company.groups?.length) parts.push(company.groups.join(', '));
      if (!parts.length) parts.push(t('companies.adminsOnly'));
    }
    if (company.portal_host) parts.push(company.portal_host);
    return parts.join(' · ');
  }
</script>

{#if error}
  <Alert variant="destructive"><AlertDescription>{t('companies.loadFailed', { error })}</AlertDescription></Alert>
{:else if !admin}
  <Skeleton class="h-40 w-full" />
{:else}
  <SettingsSection title={t('companies.list.title')} description={t('companies.list.description')}>
    <ul class="divide-y rounded-md border bg-muted/40">
      {#each admin.companies as company (company.id)}
        <li class="flex items-center gap-2 px-2 py-2">
          <span class="size-2.5 shrink-0 rounded-full" style:background-color={companyColor(company.color)} aria-hidden="true"></span>
          <button type="button" class="min-w-0 flex-1 text-left" onclick={() => open(company)}>
            <span class="flex items-center gap-2 text-sm font-medium">
              <span class="truncate">{company.name}</span>
              <span class="shrink-0 font-mono text-xs text-muted-foreground">{company.short}</span>
              {#if !company.active}<Badge variant="outline" class="shrink-0">{t('companies.inactive')}</Badge>{/if}
            </span>
            <span class="block truncate text-xs text-muted-foreground">{meta(company)}</span>
          </button>
          <span class="max-sm:hidden">
            <Hint text={t('companies.edit')}>
              <Button size="icon-sm" variant="ghost" onclick={() => open(company)} aria-label={t('companies.edit')}><Pencil /></Button>
            </Hint>
          </span>
          {#if admin.companies.length > 1}
            <Hint text={t('companies.delete')}>
              <Button size="icon-sm" variant="ghost" class="text-destructive" onclick={() => remove(company)} aria-label={t('companies.delete')}><Trash2 /></Button>
            </Hint>
          {/if}
        </li>
      {/each}
    </ul>
    <div class="flex flex-wrap gap-2">
      <Button size="sm" onclick={() => open(null)}><Plus />{t('companies.create')}</Button>
    </div>
  </SettingsSection>

  <CompanySheet bind:open={sheetOpen} company={editing} accounts={admin.accounts} groups={admin.groups} onsaved={reload} />
{/if}
