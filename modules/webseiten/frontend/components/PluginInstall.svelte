<script lang="ts">
  import { onDestroy } from 'svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { Download, KeyRound } from '@lucide/svelte';
  import { PLUGIN_URL, probePlugin, type PluginProbe } from '../lib/api';

  /**
   * Das Plugin „WebSuite für WordPress“ auf eine Seite bringen - halbautomatisch: WordPress lässt
   * über seine API nur Plugins von wordpress.org installieren. Der Knopf lädt die ZIP herunter und
   * öffnet in WordPress „Plugin hochladen“; danach fragt die WebSuite nach, bis das Plugin antwortet
   * (`/api/webseiten/probe`, ohne Anmeldung).
   *
   * Zu sehen ist der Kasten, sobald unter der Adresse WordPress antwortet - oder immer (`always`),
   * etwa auf einer Seite, die schon als WordPress angelegt ist, deren REST-API aber zu ist.
   */
  interface Props {
    url: string;
    /** Eine Verbindung ist schon gewählt - dann kein Knopf fürs Anwendungspasswort. */
    connected?: boolean;
    always?: boolean;
  }

  let { url, connected = false, always = false }: Props = $props();

  const POLL_MS = 4000;
  const GIVE_UP_MS = 15 * 60 * 1000;

  let result = $state<PluginProbe | null>(null);
  let checking = $state(false);
  let waitingSince = $state<number | null>(null);
  let timer: ReturnType<typeof setTimeout> | null = null;
  let asked = '';

  const address = $derived(url.trim());
  const valid = $derived(/^(https?:\/\/)?[^\s/.]+\.[^\s]+$/i.test(address));
  const base = $derived((/^https?:\/\//i.test(address) ? address : `https://${address}`).replace(/\/+$/, ''));
  const admin = $derived(result?.admin || `${base}/wp-admin/`);
  const shown = $derived(valid && (always || Boolean(result?.wordpress)));

  async function check(): Promise<void> {
    const target = address;
    asked = target;
    checking = true;
    try {
      const next = await probePlugin(target);
      if (asked !== target) return;
      result = next;
    } catch {
      if (asked === target) result = null;
    } finally {
      if (asked === target) checking = false;
    }
  }

  // Die Adresse ändert sich beim Tippen - erst nachsehen, wenn sie eine Weile steht.
  $effect(() => {
    const target = address;
    stopWaiting();
    result = null;
    if (!valid) return;
    const pause = setTimeout(() => target === address && void check(), 600);
    return () => clearTimeout(pause);
  });

  function stopWaiting() {
    if (timer) clearTimeout(timer);
    timer = null;
    waitingSince = null;
  }

  function poll() {
    timer = setTimeout(async () => {
      await check();
      if (waitingSince === null) return;
      if (result?.plugin) {
        stopWaiting();
        toast.success(t('webseiten.plugin.toast.ready'));
      } else if (Date.now() - waitingSince > GIVE_UP_MS) {
        stopWaiting();
        toast.warning(t('webseiten.plugin.toast.timeout'));
      } else {
        poll();
      }
    }, POLL_MS);
  }

  function install() {
    // Erst das Fenster - Browser lassen es nur direkt aus dem Klick heraus zu.
    window.open(`${admin}plugin-install.php?tab=upload`, '_blank', 'noopener');
    const link = document.createElement('a');
    link.href = PLUGIN_URL;
    link.download = 'websuite-wordpress.zip';
    link.click();
    stopWaiting();
    waitingSince = Date.now();
    poll();
  }

  function appPassword() {
    window.open(`${admin}authorize-application.php?app_name=WebSuite`, '_blank', 'noopener');
  }

  onDestroy(stopWaiting);

  const phase = $derived(
    result?.plugin ? 'ready' : waitingSince !== null ? 'waiting' : checking && !result ? 'checking' : result?.wordpress ? 'missing' : 'unknown'
  );
  const dot = $derived(
    { ready: 'bg-success', waiting: 'bg-primary animate-pulse', checking: 'bg-muted-foreground/40', missing: 'bg-warning', unknown: 'bg-muted-foreground/40' }[phase]
  );
</script>

{#if shown}
  <div class="space-y-3 rounded-md border bg-muted/40 p-3">
    <div class="flex items-center gap-2">
      <Hint text={t(`webseiten.plugin.state.${phase}`)}>
        <span class="inline-block size-2.5 shrink-0 rounded-full {dot}" role="img" aria-label={t(`webseiten.plugin.state.${phase}`)}></span>
      </Hint>
      <h3 class="flex min-w-0 items-center gap-1 text-sm font-medium">
        <span class="truncate">{t('webseiten.plugin.title')}</span>
        <InfoHint text={t('webseiten.plugin.hint')} />
      </h3>
    </div>
    {#if phase === 'waiting'}
      <p class="text-xs text-muted-foreground">{t('webseiten.plugin.state.waiting')}</p>
    {/if}
    {#if phase !== 'ready' || !connected}
      <div class="flex flex-wrap gap-2">
        {#if phase !== 'ready'}
          <Button type="button" variant="outline" size="sm" onclick={install}>
            <Download size={16} class="mr-1" />{t('webseiten.plugin.install')}
          </Button>
        {:else}
          <Button type="button" variant="outline" size="sm" onclick={appPassword}>
            <KeyRound size={16} class="mr-1" />{t('webseiten.plugin.appPassword')}
          </Button>
        {/if}
      </div>
    {/if}
  </div>
{/if}
