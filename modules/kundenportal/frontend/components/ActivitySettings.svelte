<!--
  „Anmeldungen“ auf der Kontoseite des Portals (0.6): die letzten Anmeldungen mit Zeit, Browser und
  gekürzter Adresse, ob sie noch offen sind - und andere Sitzungen beenden (frisch angemeldet, den
  Dialog bringt `apiFetch`; `backend/activity.py`).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { LogOut, Monitor } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { endOtherSessions, endSession, loadActivity } from '../lib/api';
  import type { PortalLogin } from '../types';

  let logins = $state<PortalLogin[] | null>(null);
  let failed = $state('');
  let busy = $state(false);
  const others = $derived((logins ?? []).some((login) => login.active && !login.current));
  const when = (iso: string) => new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });

  onMount(async () => {
    try {
      logins = await loadActivity();
    } catch (e) {
      failed = (e as Error).message;
    }
  });

  async function run(job: () => Promise<{ ended: number; logins: PortalLogin[] }>) {
    busy = true;
    try {
      const result = await job();
      logins = result.logins;
      toast.success(t('kundenportal.activity.ended', { count: result.ended }));
    } catch (e) {
      toast.error(t('kundenportal.activity.failed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('kundenportal.activity.title')} description={t('kundenportal.activity.hint')}>
  <div class="space-y-4">
    {#if failed}
      <p class="text-sm text-destructive">{t('kundenportal.portal.notLoaded', { error: failed })}</p>
    {:else if logins === null}
      <Skeleton class="h-12 w-full" />
    {:else if logins.length === 0}
      <p class="text-sm text-muted-foreground">{t('kundenportal.activity.none')}</p>
    {:else}
      <ul class="divide-y rounded-md border" aria-label={t('kundenportal.activity.title')}>
        {#each logins as login (login.id)}
          <li class="flex items-center gap-3 p-3 text-sm">
            <Monitor class="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="font-medium">{login.device || t('kundenportal.activity.unknownDevice')}</span>
                {#if login.current}<Badge variant="secondary">{t('kundenportal.activity.current')}</Badge>{/if}
              </div>
              <div class="text-xs text-muted-foreground">{when(login.at)}{login.origin ? ` · ${login.origin}` : ''}</div>
            </div>
            <Hint text={login.active ? t('kundenportal.activity.active') : t('kundenportal.activity.inactive')}>
              <span class="size-2 shrink-0 rounded-full {login.active ? 'bg-primary' : 'bg-muted-foreground/40'}" role="img" aria-label={login.active ? t('kundenportal.activity.active') : t('kundenportal.activity.inactive')}></span>
            </Hint>
            {#if login.active && !login.current}
              <Hint text={t('kundenportal.activity.end')}>
                <Button size="icon" variant="ghost" class="size-8" disabled={busy} aria-label={t('kundenportal.activity.end')} onclick={() => run(() => endSession(login.id))}><LogOut /></Button>
              </Hint>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
    {#if others}
      <Button variant="outline" disabled={busy} onclick={() => run(endOtherSessions)}><LogOut />{t('kundenportal.activity.endOthers')}</Button>
    {/if}
  </div>
</SettingsSection>
