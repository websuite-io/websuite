<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LoaderCircle } from '@lucide/svelte';
  import { loadConnection, saveConnection, testConnection } from '../lib/connection';

  /**
   * Wo Libre Workspace ist: Adresse der Erweiterung, Portal, Schlüssel.
   * In der Einrichtung und in der App „Server", solange keine Verbindung steht.
   * `onconnected` läuft, sobald die Prüfung gelingt.
   */
  let { onconnected }: { onconnected?: () => void } = $props();

  let url = $state('');
  let portalUrl = $state('');
  let key = $state('');
  let hasKey = $state(false);
  let busy = $state(false);

  onMount(async () => {
    try {
      const c = await loadConnection();
      url = c.url || c.default_url;
      portalUrl = c.portal_url;
      hasKey = c.has_key;
    } catch {
      // Ohne gespeicherte Werte bleibt das Formular leer - eintragen geht trotzdem.
    }
  });

  async function saveAndTest() {
    busy = true;
    try {
      const saved = await saveConnection({ url, portal_url: portalUrl, key });
      hasKey = saved.has_key;
      key = '';
      const result = await testConnection();
      if (result.ok) {
        toast.success(t('libreworkspace.connection.ok'));
        onconnected?.();
      } else {
        toast.error(t('libreworkspace.connection.failed'), { description: result.detail });
      }
    } catch (e) {
      toast.error(t('libreworkspace.connection.saveFailed'), {
        description: e instanceof Error ? e.message : String(e)
      });
    } finally {
      busy = false;
    }
  }
</script>

<form class="space-y-4" onsubmit={(e) => (e.preventDefault(), saveAndTest())}>
  <div class="space-y-1.5">
    <Label for="lw-url" class="flex items-center gap-1.5">
      {t('libreworkspace.connection.url')}
      <InfoHint text={t('libreworkspace.connection.urlHint')} />
    </Label>
    <Input id="lw-url" bind:value={url} placeholder="http://127.0.0.1:11124" autocomplete="off" />
  </div>
  <div class="space-y-1.5">
    <Label for="lw-key" class="flex items-center gap-1.5">
      {t('libreworkspace.connection.key')}
      <InfoHint text={t('libreworkspace.connection.keyHint')} />
    </Label>
    <Input
      id="lw-key"
      type="password"
      bind:value={key}
      placeholder={hasKey ? t('libreworkspace.connection.keyStored') : 'lwms_…'}
      autocomplete="off"
    />
  </div>
  <div class="space-y-1.5">
    <Label for="lw-portal" class="flex items-center gap-1.5">
      {t('libreworkspace.connection.portalUrl')}
      <InfoHint text={t('libreworkspace.connection.portalUrlHint')} />
    </Label>
    <Input id="lw-portal" bind:value={portalUrl} placeholder="https://portal.example.org" autocomplete="off" />
  </div>
  <Button type="submit" variant="outline" disabled={busy || !url || (!key && !hasKey)}>
    {#if busy}<LoaderCircle class="animate-spin" />{/if}
    {t('libreworkspace.connection.saveAndTest')}
  </Button>
</form>
