<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { statusLabelKey, statusVariant } from '../lib/billing';

  let { status }: { status: string } = $props();
</script>

<Badge variant={statusVariant(status)}>{t(statusLabelKey(status))}</Badge>
