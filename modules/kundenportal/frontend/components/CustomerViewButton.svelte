<script lang="ts">
  import { Eye } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { startPreview } from '../lib/api';

  /**
   * „Kundenansicht“ an der Organisation (`crm.organization.actions`, Kunden-Portal 0.5): öffnet das
   * Portal in einem neuen Tab so, wie der Kunde dieser Organisation es sieht - nur lesen. Ob man es
   * darf, sagt der Server; die Fehlermeldung kommt als Toast.
   */
  let { organizationId = '' }: { organizationId?: string } = $props();

  let busy = $state(false);

  async function open() {
    // Den Tab sofort im Klick öffnen - nach dem Warten auf den Server hielte der Browser ihn für ein Popup.
    const tab = window.open('', '_blank');
    busy = true;
    try {
      await startPreview(organizationId);
      if (tab) tab.location.href = '/kundenportal';
      else window.location.assign('/kundenportal');
    } catch (e) {
      tab?.close();
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

{#if organizationId}
  <Hint text={t('kundenportal.preview.open')}>
    <Button variant="ghost" size="icon" onclick={open} disabled={busy} aria-label={t('kundenportal.preview.open')}>
      <Eye size={16} />
    </Button>
  </Hint>
{/if}
