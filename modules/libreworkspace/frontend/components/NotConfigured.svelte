<script lang="ts">
  import { ServerOff } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import ConnectionForm from './ConnectionForm.svelte';

  /**
   * Libre Workspace antwortet nicht oder ist nicht eingerichtet. Ein
   * Administrator trägt die Verbindung gleich hier ein; steht sie, lädt die
   * Seite neu.
   */
  let { message, staff = false }: { message: string; staff?: boolean } = $props();
</script>

<div class="rounded-lg border border-dashed bg-card p-6 text-sm">
  <div class="flex items-start gap-3">
    <ServerOff class="mt-0.5 size-5 shrink-0 text-muted-foreground" />
    <div class="w-full max-w-md space-y-4">
      <div class="space-y-1">
        <p class="font-medium">{t('libreworkspace.unreachable.title')}</p>
        <p class="text-muted-foreground">{message}</p>
      </div>
      {#if staff}
        <ConnectionForm onconnected={() => location.reload()} />
      {/if}
    </div>
  </div>
</div>
