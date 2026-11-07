<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyScope from '#core/shell/CompanyScope.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadSlaSettings, saveSla, useSharedSla, type SlaScoped } from '../lib/api';
  import type { BusinessHours, SlaKind } from '../lib/sla';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { PRIORITIES } from '../lib/status';

  /**
   * Fristen je Priorität - in Stunden eingegeben, in Minuten gespeichert (`backend/sla.py`). Ab zwei
   * Unternehmen oben „Für alle · Für …“ (Stufe 6): ein Unternehmen ohne eigene Fristen zeigt die für
   * alle; Speichern legt eigene an, „Werte für alle nehmen“ entfernt sie wieder.
   */
  let enabled = $state(false);
  let hours = $state<Record<string, Record<SlaKind, string>>>({});
  let loaded = $state(false);
  let busy = $state(false);
  let company = $state('');
  let own = $state(false);
  let ownCompanies = $state<string[]>([]);
  let sharedAllowed = $state(true);

  const KINDS: SlaKind[] = ['response', 'resolve'];
  /** Geschäftszeiten (Ticket 0.6) - Wochentage 0 = Montag. */
  const DAYS = [0, 1, 2, 3, 4, 5, 6];
  let business = $state<BusinessHours>(defaultHours());
  let holidaysText = $state('');

  function defaultHours(): BusinessHours {
    return { enabled: false, days: [0, 1, 2, 3, 4], start: '08:00', end: '17:00', timezone: 'Europe/Berlin', holidays: [] };
  }

  function toggleDay(day: number) {
    business.days = business.days.includes(day) ? business.days.filter((d) => d !== day) : [...business.days, day].sort();
  }

  function show(settings: SlaScoped) {
    enabled = settings.enabled;
    business = { ...defaultHours(), ...(settings.hours ?? {}) } as BusinessHours;
    holidaysText = (business.holidays ?? []).join('\n');
    own = settings.own;
    if (settings.own_companies) ownCompanies = settings.own_companies;
    if (settings.shared_allowed !== undefined) sharedAllowed = settings.shared_allowed;
    hours = Object.fromEntries(
      PRIORITIES.map((p) => [
        p.value,
        Object.fromEntries(KINDS.map((k) => {
          const minutes = settings.targets[p.value]?.[k];
          return [k, minutes ? String(Math.round((minutes / 60) * 100) / 100) : ''];
        })) as Record<SlaKind, string>
      ])
    );
  }

  async function load() {
    try {
      show(await loadSlaSettings(company));
      loaded = true;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  onMount(() => {
    companies.ensure();
    void load();
  });

  async function save() {
    busy = true;
    try {
      const targets = Object.fromEntries(
        PRIORITIES.map((p) => [
          p.value,
          Object.fromEntries(
            KINDS.flatMap((k) => {
              const value = Number(String(hours[p.value]?.[k] ?? '').replace(',', '.'));
              return value > 0 ? [[k, Math.round(value * 60)]] : [];
            })
          )
        ])
      );
      const holidays = holidaysText.split(/[\s,;]+/).map((d) => d.trim()).filter(Boolean);
      const saved = await saveSla(company, { enabled, targets, hours: { ...business, holidays } });
      own = saved.own;
      if (company && !ownCompanies.includes(company)) ownCompanies = [...ownCompanies, company];
      toast.success(t('tickets.sla.saved'), saved.refresh_queued ? { description: t('tickets.sla.refreshQueued') } : undefined);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  async function backToShared() {
    busy = true;
    try {
      const shared = await useSharedSla(company);
      show(shared);
      ownCompanies = ownCompanies.filter((id) => id !== company);
      toast.success(t('tickets.sla.usingShared'), shared.refresh_queued ? { description: t('tickets.sla.refreshQueued') } : undefined);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('tickets.sla.title')} description={t('tickets.sla.description')}>
  {#if !loaded}
    <Skeleton class="h-32 w-full" />
  {:else}
    <div class="space-y-4">
      <CompanyScope bind:value={company} own={ownCompanies} shared={sharedAllowed} onchange={() => void load()} />
      <div class="flex items-center gap-2">
        <Switch id="sla-enabled" bind:checked={enabled} />
        <Label for="sla-enabled">{t('tickets.sla.enabled')}</Label>
      </div>
      <div class="grid grid-cols-[auto_1fr_1fr] items-center gap-x-3 gap-y-2 {enabled ? '' : 'opacity-50'}" aria-disabled={!enabled || undefined}>
        <span></span>
        <span class="text-xs text-muted-foreground">{t('tickets.sla.response')}</span>
        <span class="text-xs text-muted-foreground">{t('tickets.sla.resolve')}</span>
        {#each PRIORITIES as p (p.value)}
          <span class="text-sm font-medium">{t(p.labelKey)}</span>
          {#each KINDS as k (k)}
            <Input
              type="number"
              min="0"
              step="0.5"
              inputmode="decimal"
              class="h-9"
              placeholder={t('tickets.sla.none')}
              aria-label="{t(p.labelKey)} - {t(`tickets.sla.${k}`)}"
              disabled={!enabled}
              bind:value={hours[p.value][k]}
            />
          {/each}
        {/each}
      </div>
      <div class="space-y-4 rounded-md border bg-muted/40 p-3 {enabled ? '' : 'opacity-50'}">
        <div class="flex items-center gap-2">
          <Switch id="sla-hours" bind:checked={business.enabled} disabled={!enabled} />
          <Label for="sla-hours" class="inline-flex items-center gap-1.5">{t('tickets.sla.hours')}<InfoHint text={t('tickets.sla.hoursHint')} /></Label>
        </div>
        {#if business.enabled}
          <div class="flex flex-wrap gap-2" role="group" aria-label={t('tickets.sla.days')}>
            {#each DAYS as day (day)}
              <Button
                size="sm"
                variant={business.days.includes(day) ? 'default' : 'outline'}
                aria-pressed={business.days.includes(day)}
                disabled={!enabled}
                onclick={() => toggleDay(day)}>{t(`tickets.sla.day.${day}`)}</Button
              >
            {/each}
          </div>
          <div class="grid grid-cols-2 gap-3 sm:max-w-sm">
            <div class="space-y-1.5">
              <Label for="sla-start">{t('tickets.sla.start')}</Label>
              <Input id="sla-start" type="time" class="h-9" bind:value={business.start} disabled={!enabled} />
            </div>
            <div class="space-y-1.5">
              <Label for="sla-end">{t('tickets.sla.end')}</Label>
              <Input id="sla-end" type="time" class="h-9" bind:value={business.end} disabled={!enabled} />
            </div>
          </div>
          <div class="space-y-1.5">
            <Label for="sla-holidays" class="inline-flex items-center gap-1.5">{t('tickets.sla.holidays')}<InfoHint text={t('tickets.sla.holidaysHint')} /></Label>
            <Textarea id="sla-holidays" rows={3} class="font-mono text-sm" placeholder="2026-12-24&#10;2026-12-25" bind:value={holidaysText} disabled={!enabled} />
          </div>
        {/if}
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button onclick={save} disabled={busy}>{t('tickets.sla.save')}</Button>
        {#if company && own}
          <Button variant="outline" onclick={backToShared} disabled={busy}>{t('companies.scope.useShared')}</Button>
        {/if}
      </div>
    </div>
  {/if}
</SettingsSection>
