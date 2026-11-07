<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { statusLabelKey, statusVariant } from '../lib/status';

  let { status }: { status: string } = $props();
</script>

<!-- Leer: bei gemeinsamer Kundenkartei in diesem Unternehmen ohne Status (CRM 0.8). -->
{#if status}
  <Badge variant={statusVariant(status)}>{t(statusLabelKey(status))}</Badge>
{:else}
  <span class="text-muted-foreground">–</span>
{/if}
