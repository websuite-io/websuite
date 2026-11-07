<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Download, LoaderCircle } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { AppInstallFailed, installAppTemplate, loadAppTemplate, type AppTemplateState } from '#core/api/apps.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Eine App-Vorlage eines Moduls installieren (`/api/apps/templates/<id>`): der Knopf, solange sie
   * fehlt und der Server einen Installer hat (Libre Workspace); während der Installation der
   * Fortschritt. Ist sie da, ruft er `oninstalled` - die Einstellungen finden sie dann.
   */
  let { template, name, oninstalled }: { template: string; name: string; oninstalled?: () => void } = $props();

  let current = $state<AppTemplateState | null>(null);
  let busy = $state(false);
  let timer: ReturnType<typeof setInterval> | undefined;

  async function refresh() {
    const before = current?.state;
    current = await loadAppTemplate(template).catch(() => current);
    if (current?.state === 'installing') follow();
    else stop();
    if (before === 'installing' && current?.state === 'installed') {
      toast.success(t('appTemplates.installed', { name }));
      oninstalled?.();
    }
  }

  function follow() {
    timer ??= setInterval(refresh, 5000);
  }

  function stop() {
    clearInterval(timer);
    timer = undefined;
  }

  onMount(refresh);
  onDestroy(stop);

  async function install(force = false) {
    busy = true;
    try {
      current = await installAppTemplate(template, force);
      toast.success(t('appTemplates.started'));
      follow();
    } catch (e) {
      const ask =
        e instanceof AppInstallFailed &&
        e.code === 'hardware' &&
        (await confirmAction({
          title: t('appTemplates.hardware.title'),
          description: t('appTemplates.hardware.description', { name }),
          confirmLabel: t('appTemplates.hardware.confirm')
        }));
      if (ask) return install(true);
      if (!(e instanceof AppInstallFailed && e.code === 'hardware')) toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

{#if current?.installer && current.state === 'installing'}
  <p class="flex items-center gap-2 text-sm text-muted-foreground">
    <LoaderCircle size={16} class="animate-spin motion-reduce:animate-none" />{t('appTemplates.installing', { name })}
  </p>
{:else if current?.installer && current.state !== 'installed'}
  <div class="flex items-center gap-2">
    <Button variant="outline" disabled={busy} onclick={() => install()}>
      <Download size={16} class="mr-1" />{t('appTemplates.install', { name })}
    </Button>
    <InfoHint text={t('appTemplates.install.hint', { name })} />
  </div>
{/if}
