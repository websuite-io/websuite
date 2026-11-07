<script lang="ts">
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { loadTeam, type TeamMember, type TeamScript } from '#modules/scripts/frontend/lib/scriptsApi.ts';

  /**
   * Lernstand des Teams (1.0, Recht `scripts.team`): je geteiltem Skript, wer es wie sicher kann und
   * wer fällig ist. Nur Zahlen - Aufnahmen und getippte Texte bleiben beim Konto.
   */
  let scripts = $state<TeamScript[]>([]);
  let loading = $state(true);
  let failure = $state('');

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      scripts = await loadTeam();
    } catch (e) {
      failure = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  });

  const dateFormat = $derived(new Intl.DateTimeFormat(language.locale, { dateStyle: 'medium' }));

  function lastPracticed(member: TeamMember): string {
    return member.last_practiced ? dateFormat.format(new Date(member.last_practiced)) : t('scripts.team.never');
  }
</script>

<svelte:head>
  <title>{t('scripts.team.pageTitle')}</title>
</svelte:head>

<PageShell class="space-y-8">
  <h1 class="flex items-center gap-1.5 text-2xl font-bold tracking-tight">
    {t('scripts.team.title')}
    <InfoHint text={t('scripts.team.hint')} />
  </h1>

  {#if loading}
    <div class="flex min-h-[200px] items-center justify-center" role="status" aria-label={t('scripts.ui.wirdGeladen')}>
      <div class="size-10 animate-spin rounded-full border-4 border-muted border-t-primary"></div>
    </div>
  {:else if failure}
    <p class="rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive" role="alert">{failure}</p>
  {:else if scripts.length === 0}
    <p class="rounded-lg border border-dashed bg-card p-6 text-center text-sm text-muted-foreground">{t('scripts.team.empty')}</p>
  {:else}
    {#each scripts as script (script.id)}
      <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5" aria-labelledby="team-{script.id}">
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="team-{script.id}" class="text-lg font-semibold tracking-tight">
            <a href="/scripts/{script.id}" class="hover:underline">{script.title}</a>
          </h2>
          <p class="text-xs text-muted-foreground">{t('sharing.sharedWith', { groups: script.groups.join(', ') })}</p>
        </div>
        <!-- Am Handy rollt die Tabelle zur Seite - mit der Tastatur erreichbar (axe: scrollable-region-focusable). -->
        <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
        <div class="overflow-x-auto rounded-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden" tabindex="0" role="region" aria-label={script.title}>
          <table class="w-full min-w-[560px] text-sm">
            <thead class="text-left text-xs text-muted-foreground">
              <tr>
                <th scope="col" class="py-1.5 pr-3 font-medium">{t('scripts.team.member')}</th>
                <th scope="col" class="py-1.5 pr-3 font-medium">{t('scripts.team.progress')}</th>
                <th scope="col" class="py-1.5 pr-3 text-right font-medium">{t('scripts.team.mastered')}</th>
                <th scope="col" class="py-1.5 pr-3 text-right font-medium">{t('scripts.team.due')}</th>
                <th scope="col" class="py-1.5 pr-3 text-right font-medium">{t('scripts.team.runs')}</th>
                <th scope="col" class="py-1.5 font-medium">{t('scripts.team.last')}</th>
              </tr>
            </thead>
            <tbody>
              {#each script.members as member (member.username)}
                <tr class="border-t">
                  <th scope="row" class="py-2 pr-3 text-left font-normal">{member.name}</th>
                  <td class="py-2 pr-3">
                    <div class="flex items-center gap-2">
                      <Progress value={member.percent} class="h-1.5 w-24" aria-label={t('scripts.team.percent', { name: member.name, percent: member.percent })} />
                      <span class="tabular-nums text-xs text-muted-foreground">{member.percent} %</span>
                    </div>
                  </td>
                  <td class="py-2 pr-3 text-right tabular-nums">{t('scripts.team.ofSections', { count: member.mastered, total: member.sections })}</td>
                  <td class="py-2 pr-3 text-right tabular-nums {member.due > 0 ? 'text-primary' : ''}">{member.due}</td>
                  <td class="py-2 pr-3 text-right tabular-nums">{member.runs}</td>
                  <td class="py-2 text-xs text-muted-foreground">{lastPracticed(member)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>
    {/each}
  {/if}
</PageShell>
