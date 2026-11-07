<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Layers } from '@lucide/svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ALL, companyColor } from '#core/api/companies.ts';
  import { companies } from './companies.svelte.ts';

  /**
   * Der Abschnitt „Unternehmen“ im Konto-Menü (Profilbild oben rechts, Core 1.3.5) - nur, wenn das
   * Konto zu mindestens zwei Unternehmen gehört: „Alle“ und jedes Unternehmen mit seinem Farbpunkt,
   * Häkchen beim gewählten. Ein Wechsel lädt die Seite neu (`companies.choose`). Steht innerhalb von
   * `DropdownMenu.Content`; einen eigenen Knopf in der Kopfzeile gibt es nicht.
   */
  $effect(() => companies.ensure());

  let busy = $state(false);

  async function choose(id: string) {
    if (id === companies.active || busy) return;
    busy = true;
    try {
      await companies.choose(id);
    } catch (e) {
      busy = false;
      toast.error(t('companies.switchFailed'), { description: (e as Error).message });
    }
  }
</script>

{#if companies.several}
  <DropdownMenu.Label class="text-xs font-normal text-muted-foreground">{t('companies.title')}</DropdownMenu.Label>
  <DropdownMenu.RadioGroup value={companies.active} onValueChange={(value: string) => choose(value)}>
    <DropdownMenu.RadioItem value={ALL} closeOnSelect disabled={busy}>
      <Layers class="text-muted-foreground" aria-hidden="true" />
      {t('companies.all')}
    </DropdownMenu.RadioItem>
    {#each companies.list as company (company.id)}
      <DropdownMenu.RadioItem value={company.id} closeOnSelect disabled={busy}>
        <span class="flex size-4 shrink-0 items-center justify-center" aria-hidden="true">
          <span class="size-2.5 rounded-full" style:background-color={companyColor(company.color)}></span>
        </span>
        <span class="min-w-0 flex-1 truncate">{company.name}</span>
        <span class="text-xs text-muted-foreground tabular-nums">{company.short}</span>
      </DropdownMenu.RadioItem>
    {/each}
  </DropdownMenu.RadioGroup>
  <DropdownMenu.Separator />
{/if}
