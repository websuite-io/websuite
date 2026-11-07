<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Copy, FlaskConical, KeyRound, RotateCcw } from '@lucide/svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { generate, getState, renewPasswords, resetAll, type DemoState } from '../api';

  /** Zustand der Demo, Knöpfe zum Erzeugen und Zurücksetzen, die Zugänge (nur Administratoren). */
  let info = $state<DemoState | null>(null);
  let failed = $state(false);
  let busy = $state(false);

  async function load() {
    try {
      info = await getState();
    } catch {
      failed = true;
    }
  }

  onMount(async () => {
    if (await requireUser()) await load();
  });

  async function run(action: () => Promise<DemoState>, done: string) {
    busy = true;
    try {
      info = await action();
      if (info.last_run?.some((r) => !r.ok)) toast.warning(t('demo.actions.failedSome'));
      else toast.success(done);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  async function reset(action: () => Promise<DemoState>, done: string) {
    const ok = await confirmAction({
      title: t('demo.actions.resetTitle'),
      description: t('demo.actions.resetText'),
      confirmLabel: t('demo.actions.resetConfirm'),
      destructive: true
    });
    if (ok) await run(action, done);
  }

  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      toast.success(t('demo.accounts.copied'));
    } catch {
      /* ohne Zwischenablage bleibt die Anzeige */
    }
  }

  const generated = $derived(info?.generated_at ?? null);
</script>

<svelte:head><title>{t('demo.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('demo.nav.overview')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('demo.adminOnly')}</p>
    {:else if failed}
      <p class="text-sm text-destructive">{t('demo.loadFailed')}</p>
    {:else if info === null}
      <Skeleton class="h-32 w-full" />
    {:else}
      <SettingsSection title={t('demo.state.title')} description={t('demo.state.hint')}>
        <div class="flex items-center gap-3">
          <FlaskConical size={20} class={info.demo ? 'text-warning' : 'text-muted-foreground'} />
          <div class="min-w-0">
            <p class="text-sm font-medium">{info.demo ? t('demo.state.isDemo') : t('demo.state.notDemo')}</p>
            <p class="text-sm text-muted-foreground">
              {#if !info.demo}
                {t('demo.state.notDemoText')}
              {:else if generated}
                {t('demo.state.generated', { date: new Date(generated).toLocaleString(language.locale) })}
              {:else}
                {t('demo.state.empty')}
              {/if}
            </p>
          </div>
        </div>
      </SettingsSection>

      {#if info.demo}
        <SettingsSection title={t('demo.actions.title')} description={t('demo.actions.hint')}>
          <div class="flex flex-wrap gap-2">
            {#if !generated}
              <Button disabled={busy} onclick={() => run(generate, t('demo.actions.generated'))}>{t('demo.actions.generate')}</Button>
            {:else}
              <Button disabled={busy} onclick={() => reset(resetAll, t('demo.actions.resetDone'))}>
                <RotateCcw size={16} class="mr-1.5" />{t('demo.actions.reset')}
              </Button>
            {/if}
          </div>
          {#if info.providers?.length}
            <ul class="divide-y rounded-md border bg-muted/40">
              {#each info.providers as provider (provider.module)}
                {@const last = info.last_run?.find((r) => r.module === provider.module)}
                <li class="flex items-center justify-between gap-3 p-3 text-sm">
                  <span class="flex items-center gap-2">
                    <Hint text={!provider.enabled ? t('demo.modules.off') : last ? last.result : ''}>
                      <span
                        class="size-2 shrink-0 rounded-full {!provider.enabled ? 'bg-muted-foreground/40' : last && !last.ok ? 'bg-destructive' : last ? 'bg-success' : 'bg-muted-foreground/40'}"
                      ></span>
                    </Hint>
                    {t(provider.label)}
                  </span>
                  {#if last?.ok && last.result}<span class="text-xs text-muted-foreground">{last.result}</span>{/if}
                </li>
              {/each}
            </ul>
          {/if}
        </SettingsSection>

        <SettingsSection title={t('demo.accounts.title')} description={t('demo.accounts.hint')}>
          {#if info.accounts?.length}
            <ul class="divide-y rounded-md border bg-muted/40">
              {#each info.accounts as account (account.username)}
                <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
                  <span class="font-medium">{t(`demo.accounts.role.${account.role}`)}</span>
                  <span class="flex items-center gap-2 font-mono text-xs">
                    {account.username} · {account.password}
                    <Hint text={t('demo.accounts.copy')}>
                      <Button variant="ghost" size="icon" aria-label={t('demo.accounts.copy')} onclick={() => copy(`${account.username} ${account.password}`)}>
                        <Copy size={14} />
                      </Button>
                    </Hint>
                  </span>
                </li>
              {/each}
            </ul>
            {#if !info.password_from_env}
              <div class="flex flex-wrap gap-2">
                <Button variant="outline" disabled={busy} onclick={() => reset(renewPasswords, t('demo.accounts.renewed'))}>
                  <KeyRound size={16} class="mr-1.5" />{t('demo.accounts.renew')}
                </Button>
              </div>
            {/if}
          {:else}
            <p class="text-sm text-muted-foreground">{t('demo.accounts.empty')}</p>
          {/if}
        </SettingsSection>
      {/if}
    {/if}
  </div>
</PageShell>
