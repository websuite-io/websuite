<!--
  „Eigene Daten“ auf der Kontoseite des Portals (Kunden-Portal 1.0, DSGVO): ein ZIP mit Profil,
  Anliegen samt öffentlichem Verlauf, eigenen Dateien und was Erweiterungen beitragen. Der Server
  verlangt eine frische Anmeldung und bremst (`backend/export.py`).
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Download } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { downloadOwnData } from '../lib/api';

  let busy = $state(false);

  async function download() {
    busy = true;
    try {
      const { blob, name } = await downloadOwnData();
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = name;
      link.click();
      URL.revokeObjectURL(link.href);
      toast.success(t('kundenportal.export.done'));
    } catch (e) {
      toast.error(t('kundenportal.export.failed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('kundenportal.export.title')} description={t('kundenportal.export.hint')}>
  <Button variant="outline" disabled={busy} onclick={download}><Download />{busy ? t('kundenportal.export.busy') : t('kundenportal.export.download')}</Button>
</SettingsSection>
