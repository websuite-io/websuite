<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ChevronDown } from '@lucide/svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Collapsible from '#core/design/ui/collapsible/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import { loadBugReports, saveBugReportSettings, setBugReportState, type BugReportInfo } from './bugReport.svelte';

  /** Einstellungen → Über (nur Admins): wohin sie gehen, und alle Meldungen. */
  let reports = $state<BugReportInfo[] | null>(null);
  let email = $state('');
  let mailReady = $state(false);
  let opened = $state<Set<string>>(new Set());

  onMount(async () => {
    try {
      const data = await loadBugReports();
      reports = data.reports;
      email = data.settings.email;
      mailReady = data.mail_ready;
    } catch (e) {
      toast.error((e as Error).message);
      reports = [];
    }
  });

  async function saveEmail() {
    try {
      const data = await saveBugReportSettings(email.trim());
      email = data.settings.email;
      mailReady = data.mail_ready;
      toast.success(t('bugreport.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function toggle(report: BugReportInfo) {
    try {
      const next = await setBugReportState(report.id, report.state === 'open' ? 'done' : 'open');
      reports = (reports ?? []).map((r) => (r.id === next.id ? next : r));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function when(iso: string) {
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  }
</script>

<!-- Ein Block: wohin Berichte gehen, darunter die Berichte (23.10.2026). -->
<SettingsSection title={t('bugreport.list.title')} description={t('bugreport.settings.hint')}>
  <div class="space-y-4">
    <form class="space-y-1.5" onsubmit={(e) => { e.preventDefault(); void saveEmail(); }}>
      <label class="text-sm font-medium" for="bug-email">{t('bugreport.settings.email')}</label>
      <div class="flex gap-2">
        <Input id="bug-email" type="email" placeholder="support@example.org" bind:value={email} />
        <Button type="submit" variant="outline">{t('common.save')}</Button>
      </div>
      {#if !mailReady}<p class="text-xs text-muted-foreground">{t('bugreport.settings.noSmtp')}</p>{/if}
    </form>

    {#if reports === null}
      <Skeleton class="h-24 w-full" />
    {:else if !reports.length}
      <p class="text-sm text-muted-foreground">{t('bugreport.list.empty')}</p>
    {:else}
      <ul class="divide-y rounded-md border">
        {#each reports as report (report.id)}
          <li class="space-y-2 p-3 text-sm">
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div class="min-w-0 space-y-0.5">
                <p class="font-medium whitespace-pre-line">{report.what}</p>
                <p class="text-xs text-muted-foreground">{report.user} · {when(report.created_at)} · {report.page}</p>
              </div>
              <div class="flex items-center gap-2">
                <Badge variant={report.state === 'open' ? 'default' : 'outline'}>{t(`bugreport.list.${report.state}`)}</Badge>
                <Button variant="ghost" size="sm" onclick={() => toggle(report)}>
                  {report.state === 'open' ? t('bugreport.list.markDone') : t('bugreport.list.reopen')}
                </Button>
              </div>
            </div>
            {#if report.expected}<p class="text-muted-foreground whitespace-pre-line">{t('bugreport.expected')} {report.expected}</p>{/if}
            <div class="flex flex-wrap gap-3 text-xs">
              {#if report.screenshot}<a class="text-primary hover:underline" href={report.screenshot} target="_blank" rel="noopener">{t('bugreport.list.screenshot')}</a>{/if}
              {#if report.delivered}<span class="text-muted-foreground">{report.delivered}</span>{/if}
            </div>
            <Collapsible.Root open={opened.has(report.id)} onOpenChange={(o) => { const n = new Set(opened); if (o) n.add(report.id); else n.delete(report.id); opened = n; }}>
              <Collapsible.Trigger class="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
                <ChevronDown size={14} class="transition-transform duration-200 {opened.has(report.id) ? 'rotate-180' : ''}" />
                {t('bugreport.list.details')}
              </Collapsible.Trigger>
              <Collapsible.Content>
                <pre class="mt-2 max-h-48 overflow-auto rounded-md border bg-muted/40 p-3 text-xs">{JSON.stringify(report.context, null, 2)}</pre>
              </Collapsible.Content>
            </Collapsible.Root>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</SettingsSection>
