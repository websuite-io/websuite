<script lang="ts">
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    COMPANY_COLORS,
    HOST_PATTERN,
    SHORT_PATTERN,
    companyColor,
    createCompany,
    deleteCompanyLogo,
    shortOf,
    updateCompany,
    uploadCompanyLogo,
    type CompaniesAdmin,
    type CompanyDraft,
    type CompanyInfo
  } from '#core/api/companies.ts';

  /**
   * Ein Unternehmen anlegen oder bearbeiten: Name, Kurzzeichen (folgt dem Namen, bis man es selbst
   * ändert), Farbe, Adresse des Kunden-Portals, Absender der Mails, aktiv - und wer dazugehört: alle
   * Konten des Teams, Gruppen oder einzelne Konten. Geprüft wird am Server (`companies.clean_definition`).
   * Fürs Kunden-Portal (Stufe 4): eine eigene Farbe (`#rrggbb`) und das Logo - hochgeladen sofort,
   * nur bei einem schon angelegten Unternehmen; der Server nimmt nur PNG, JPEG, WebP.
   */
  interface Props {
    open: boolean;
    company: CompanyInfo | null;
    accounts: CompaniesAdmin['accounts'];
    groups: string[];
    onsaved: () => void;
  }

  let { open = $bindable(), company, accounts, groups, onsaved }: Props = $props();

  function empty(): CompanyDraft {
    return { name: '', short: '', color: 'series-2', active: true, number_prefix: false, portal_host: '', mail_from: '', groups: [], members: [] };
  }

  let draft = $state<CompanyDraft>(empty());
  let shortTouched = $state(false);
  let saving = $state(false);
  let search = $state('');
  /** Das Logo fürs Portal - geht sofort an den Server, nicht erst mit „Speichern“. */
  let logo = $state<string | null>(null);
  let logoBusy = $state(false);
  let logoInput = $state<HTMLInputElement | null>(null);

  $effect(() => {
    if (!open) return;
    const source = company;
    draft = source
      ? {
          name: source.name, short: source.short, color: source.color, active: source.active,
          number_prefix: source.number_prefix ?? false,
          portal_host: source.portal_host ?? '', mail_from: source.mail_from ?? '',
          groups: [...(source.groups ?? [])], members: [...(source.members ?? [])]
        }
      : empty();
    shortTouched = Boolean(source);
    search = '';
    logo = source?.logo ?? null;
  });

  async function changeLogo(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file || !company) return;
    logoBusy = true;
    try {
      logo = (await uploadCompanyLogo(company.id, file)).logo ?? null;
      toast.success(t('companies.logo.saved'));
      onsaved();
    } catch (e) {
      toast.error(t('companies.logo.failed'), { description: (e as Error).message });
    } finally {
      logoBusy = false;
    }
  }

  async function removeLogo() {
    if (!company) return;
    logoBusy = true;
    try {
      logo = (await deleteCompanyLogo(company.id)).logo ?? null;
      toast.success(t('companies.logo.removed'));
      onsaved();
    } catch (e) {
      toast.error(t('companies.logo.failed'), { description: (e as Error).message });
    } finally {
      logoBusy = false;
    }
  }

  /** Eine eigene Farbe (`#rrggbb`) statt eines Tokens - der Farbwähler liefert immer dieses Format. */
  const customColor = $derived(draft.color.startsWith('#') ? draft.color : '');

  // Das Kurzzeichen folgt dem Namen, bis man es selbst ändert.
  $effect(() => {
    if (!company && !shortTouched) draft.short = shortOf(draft.name);
  });

  let everyone = $derived(draft.groups.includes('*'));
  let shortValid = $derived(SHORT_PATTERN.test(draft.short));
  let hostValid = $derived(!draft.portal_host || HOST_PATTERN.test(draft.portal_host.trim().toLowerCase()));
  let ready = $derived(Boolean(draft.name.trim()) && shortValid && hostValid);
  let shown = $derived(
    accounts.filter((account) => !search.trim() || account.username.toLowerCase().includes(search.trim().toLowerCase()))
  );

  function toggle(list: 'groups' | 'members', value: string, on: boolean) {
    draft[list] = on ? [...new Set([...draft[list], value])] : draft[list].filter((entry) => entry !== value);
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!ready) return;
    saving = true;
    const body: CompanyDraft = {
      ...draft,
      name: draft.name.trim(),
      portal_host: draft.portal_host.trim().toLowerCase(),
      mail_from: draft.mail_from.trim(),
      groups: everyone ? ['*'] : draft.groups.filter((g) => g !== '*')
    };
    try {
      const saved = company ? await updateCompany(company.id, body) : await createCompany(body);
      toast.success(t(company ? 'companies.saved' : 'companies.created', { name: saved.name }));
      open = false;
      onsaved();
    } catch (e) {
      toast.error(t('companies.notSaved'), { description: (e as Error).message });
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{company ? t('companies.edit.title') : t('companies.create.title')}</Sheet.Title>
      {#if company}<Sheet.Description class="font-mono">{company.short}</Sheet.Description>{/if}
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="grid gap-4 sm:grid-cols-[1fr_8rem]">
        <div class="space-y-1.5">
          <Label for="co-name">{t('companies.name')}</Label>
          <Input id="co-name" bind:value={draft.name} maxlength={80} required />
        </div>
        <div class="space-y-1.5">
          <Label for="co-short" class="inline-flex items-center gap-1.5">{t('companies.short')}<InfoHint text={t('companies.short.hint')} /></Label>
          <Input
            id="co-short"
            class="font-mono uppercase"
            value={draft.short}
            maxlength={6}
            aria-invalid={draft.short !== '' && !shortValid}
            oninput={(e: Event) => {
              shortTouched = true;
              draft.short = (e.currentTarget as HTMLInputElement).value.toUpperCase().replace(/[^A-Z0-9]/g, '');
            }}
          />
          {#if draft.short !== '' && !shortValid}<p class="text-xs text-destructive">{t('companies.short.invalid')}</p>{/if}
        </div>
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="co-number-prefix" class="inline-flex min-w-0 items-center gap-1.5">
          {t('companies.numberPrefix')}<InfoHint text={t('companies.numberPrefix.hint', { example: `${draft.short || 'OM'}-O13418PR1T1` })} />
        </Label>
        <Switch id="co-number-prefix" checked={draft.number_prefix} onCheckedChange={(v: boolean) => (draft.number_prefix = v)} />
      </div>
      <div class="space-y-1.5">
        <Label id="co-color-label" class="inline-flex items-center gap-1.5">{t('companies.color')}<InfoHint text={t('companies.color.hint')} /></Label>
        <div class="flex flex-wrap gap-2" role="radiogroup" aria-labelledby="co-color-label">
          {#each COMPANY_COLORS as color, index (color)}
            <button
              type="button"
              role="radio"
              aria-checked={draft.color === color}
              aria-label={t('companies.color.option', { n: index + 1 })}
              title={t('companies.color.option', { n: index + 1 })}
              onclick={() => (draft.color = color)}
              class="flex size-8 items-center justify-center rounded-full border transition-colors {draft.color === color
                ? 'border-foreground'
                : 'border-transparent hover:border-border'}"
            >
              <span class="size-5 rounded-full" style:background-color={companyColor(color)}></span>
            </button>
          {/each}
          <!-- Eine eigene Farbe, etwa die des Logos - nur #rrggbb, der Server prüft es noch einmal. -->
          <Hint text={t('companies.color.custom')}>
            <label
              class="relative flex size-8 cursor-pointer items-center justify-center rounded-full border transition-colors {customColor
                ? 'border-foreground'
                : 'border-transparent hover:border-border'}"
            >
              <span class="size-5 rounded-full border border-dashed" style:background-color={customColor || 'transparent'}></span>
              <input
                type="color"
                class="absolute inset-0 cursor-pointer opacity-0"
                aria-label={t('companies.color.custom')}
                value={customColor || '#2a78d6'}
                oninput={(e: Event) => (draft.color = (e.currentTarget as HTMLInputElement).value.toLowerCase())}
              />
            </label>
          </Hint>
        </div>
      </div>
      <div class="space-y-1.5">
        <Label class="inline-flex items-center gap-1.5">{t('companies.logo')}<InfoHint text={t('companies.logo.hint')} /></Label>
        {#if company}
          <div class="flex flex-wrap items-center gap-2 rounded-md border bg-muted/40 p-3">
            {#if logo}
              <img src={logo} alt={t('companies.logo')} class="mr-auto h-8 max-w-full object-contain" />
            {:else}
              <span class="mr-auto text-sm font-semibold tracking-tight">{draft.name || company.name}</span>
            {/if}
            <div class="flex flex-wrap gap-2">
              <Button type="button" size="sm" variant="outline" disabled={logoBusy} onclick={() => logoInput?.click()}>
                {logo ? t('companies.logo.change') : t('companies.logo.upload')}
              </Button>
              {#if logo}
                <Button type="button" size="sm" variant="ghost" disabled={logoBusy} onclick={removeLogo}>{t('companies.logo.remove')}</Button>
              {/if}
            </div>
            <input bind:this={logoInput} type="file" accept="image/png,image/jpeg,image/webp" class="hidden" onchange={changeLogo} />
          </div>
        {:else}
          <p class="text-sm text-muted-foreground">{t('companies.logo.afterCreate')}</p>
        {/if}
      </div>
      <div class="space-y-1.5">
        <Label for="co-host" class="inline-flex items-center gap-1.5">
          {t('companies.portalHost')}<InfoHint text={t('companies.portalHost.hint')} />
          {#if company?.portal_host && company.portal_host === draft.portal_host.trim().toLowerCase()}
            {@const allowed = company.portal_host_allowed === true}
            <Hint text={allowed ? t('companies.portalHost.allowed') : t('companies.portalHost.notAllowed')}>
              <span class="inline-block size-2 rounded-full {allowed ? 'bg-success' : 'bg-warning'}" role="img" aria-label={allowed ? t('companies.portalHost.allowed') : t('companies.portalHost.notAllowed')}></span>
            </Hint>
          {/if}
        </Label>
        <Input id="co-host" bind:value={draft.portal_host} maxlength={253} placeholder="portal.example.de" aria-invalid={!hostValid} autocapitalize="off" spellcheck={false} />
        {#if !hostValid}<p class="text-xs text-destructive">{t('companies.portalHost.invalid')}</p>{/if}
      </div>
      <div class="space-y-1.5">
        <Label for="co-mail" class="inline-flex items-center gap-1.5">{t('companies.mailFrom')}<InfoHint text={t('companies.mailFrom.hint')} /></Label>
        <Input id="co-mail" bind:value={draft.mail_from} maxlength={254} placeholder="Name <info@example.de>" autocapitalize="off" spellcheck={false} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="co-active" class="inline-flex items-center gap-1.5">{t('companies.active')}<InfoHint text={t('companies.active.hint')} /></Label>
        <Switch id="co-active" checked={draft.active} onCheckedChange={(v: boolean) => (draft.active = v)} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="co-everyone" class="inline-flex items-center gap-1.5">{t('companies.everyoneSwitch')}<InfoHint text={t('companies.everyoneSwitch.hint')} /></Label>
        <Switch id="co-everyone" checked={everyone} onCheckedChange={(v: boolean) => toggle('groups', '*', v)} />
      </div>
      {#if !everyone}
        {#if groups.length}
          <div class="space-y-1.5">
            <Label id="co-groups-label" class="inline-flex items-center gap-1.5">{t('companies.groups')}<InfoHint text={t('companies.groups.hint')} /></Label>
            <ul class="max-h-40 space-y-0.5 overflow-y-auto rounded-md border bg-muted/40 p-1.5" aria-labelledby="co-groups-label">
              {#each groups as name (name)}
                <li>
                  <label class="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm hover:bg-accent">
                    <Checkbox checked={draft.groups.includes(name)} onCheckedChange={(v) => toggle('groups', name, v === true)} />
                    {name}
                  </label>
                </li>
              {/each}
            </ul>
          </div>
        {/if}
        <div class="space-y-1.5">
          <Label for="co-members" class="inline-flex items-center gap-1.5">{t('companies.members')}<InfoHint text={t('companies.members.hint')} /></Label>
          {#if accounts.length > 8}
            <Input id="co-members" bind:value={search} placeholder={t('companies.members.search')} class="h-8" />
          {/if}
          <ul class="max-h-56 space-y-0.5 overflow-y-auto rounded-md border bg-muted/40 p-1.5">
            {#each shown as account (account.id)}
              <li>
                <label class="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm hover:bg-accent">
                  <Checkbox
                    id={accounts.length > 8 ? undefined : account === shown[0] ? 'co-members' : undefined}
                    checked={account.is_staff || draft.members.includes(account.id)}
                    disabled={account.is_staff}
                    onCheckedChange={(v) => toggle('members', account.id, v === true)}
                  />
                  <span class="min-w-0 flex-1 truncate">{account.username}</span>
                  {#if account.is_staff}<span class="text-xs text-muted-foreground">{t('companies.admin')}</span>{/if}
                </label>
              </li>
            {/each}
          </ul>
        </div>
      {/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !ready}>{saving ? t('companies.saving') : t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
