<!--
  „Anmeldung im Portal“ (Kunden-Portal 0.5) - ein Abschnitt in CRM → Einstellungen → Kunden-Portal,
  nur für Admins: dürfen sich Zugänge ohne Passwort mit einem Code per Mail anmelden, oder braucht
  jeder ein Passwort? Je Unternehmen (Core 1.3.5, Stufe 4): gespeichert am Unternehmen im Core
  (`Company.portal_code_login`), damit die Anmeldung es ohne dieses Modul liest
  (`core/backend/accounts/portal_login.py`). Ändern verlangt eine frische Anmeldung.
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { loadAllCompanies, updateCompany, type CompanyInfo } from '#core/api/companies.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { RadioGroup, RadioGroupItem } from '#core/design/ui/radio-group/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  let all = $state<CompanyInfo[] | null>(null);
  /** Unter „Alle“: welches Unternehmen - sonst leer, dann gilt das gewählte. */
  let companyId = $state('');
  let busy = $state(false);

  const id = $derived(companyId || companies.current?.id || all?.[0]?.id || '');
  const company = $derived(all?.find((entry) => entry.id === id));
  const choice = $derived(company?.portal_code_login === false ? 'password' : 'code');

  $effect(() => {
    loadAllCompanies()
      .then((result) => (all = result.companies))
      .catch((e) => toast.error((e as Error).message));
  });

  async function choose(value: string) {
    if (!company || busy || value === choice) return;
    await save({ portal_code_login: value === 'code' });
  }

  /** Zweiter Faktor für jeden Zugang dieses Unternehmens (Core 1.3.8). */
  async function requireTwoFactor(value: boolean) {
    if (!company || busy || value === Boolean(company.portal_two_factor)) return;
    await save({ portal_two_factor: value });
  }

  async function save(patch: { portal_code_login?: boolean; portal_two_factor?: boolean }) {
    if (!company) return;
    busy = true;
    try {
      const saved = await updateCompany(company.id, patch);
      all = (all ?? []).map((entry) => (entry.id === saved.id ? saved : entry));
      toast.success(t('kundenportal.login.saved'));
    } catch (e) {
      toast.error(t('kundenportal.login.saveFailed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('kundenportal.login.title')} description={t('kundenportal.login.hint')}>
  {#if all === null}
    <Skeleton class="h-16 w-full" />
  {:else}
    <CompanyField bind:value={companyId} id="kp-login-company" />
      <RadioGroup value={choice} onValueChange={choose} disabled={busy || !company} class="gap-2">
        <div class="flex items-center gap-2">
          <RadioGroupItem value="code" id="kp-login-code" />
          <Label for="kp-login-code">{t('kundenportal.login.code')}</Label>
        </div>
        <div class="flex items-center gap-2">
          <RadioGroupItem value="password" id="kp-login-password" />
          <Label for="kp-login-password">{t('kundenportal.login.password')}</Label>
        </div>
      </RadioGroup>
      <div class="flex items-center gap-2">
        <Switch id="kp-login-2fa" checked={Boolean(company?.portal_two_factor)} onCheckedChange={requireTwoFactor} disabled={busy || !company} />
        <Label for="kp-login-2fa">{t('kundenportal.login.twoFactor')}</Label>
        <InfoHint text={t('kundenportal.login.twoFactorHint')} />
      </div>
  {/if}
</SettingsSection>
