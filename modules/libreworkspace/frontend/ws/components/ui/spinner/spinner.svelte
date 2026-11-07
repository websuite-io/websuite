<script lang="ts">
  import { Loader2 } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Ein drehender Kreis - schlanke Fassung des shadcn-Spinners aus dem WebSuite-Frontend. */
  let { class: className = '', 'aria-label': ariaLabel = t('libreworkspace.ws.spinner') }
: { class?: string; 'aria-label'?: string } =
    $props();
</script>

<Loader2 role="status" aria-label={ariaLabel} class="size-4 animate-spin {className}" />
