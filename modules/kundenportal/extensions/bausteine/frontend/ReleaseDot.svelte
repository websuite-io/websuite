<!--
  Der Stand im Portal als Punkt (Platz `projekte.bausteine.asset.state`): in der Liste der Bausteine und an der
  Karte „Bausteine“ der Organisation im CRM. Hohl, damit er sich vom Stand des Bausteins (voller Punkt) abhebt:
  gelb „wartet auf Kunde“, grün „vom Kunden gesendet am …“ - der Text steht im Tooltip und für Bildschirmleser.
  Ohne Freigabe (oder ist die Erweiterung aus) erscheint nichts.
-->
<script lang="ts">
  import { untrack } from 'svelte';
  import Hint from '#core/design/Hint.svelte';
  import { cn } from '#core/design/utils.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { releaseState, requestReleaseState } from './releaseStates.svelte';

  let { assetId, class: className = '' }: { assetId?: string | null; class?: string } = $props();

  $effect(() => {
    const id = assetId;
    if (id) untrack(() => requestReleaseState(id));
  });

  let stand = $derived(assetId ? releaseState(assetId) : undefined);
  let label = $derived(
    !stand
      ? ''
      : stand.state === 'waiting'
        ? t('kundenportal.bausteine.dot.waiting')
        : t('kundenportal.bausteine.dot.sent', { date: stand.sent_at ? new Date(stand.sent_at).toLocaleDateString(language.locale) : '' })
  );
</script>

{#if stand}
  <Hint text={label}>
    <span
      class={cn('inline-block size-2.5 shrink-0 rounded-full border-2', stand.state === 'waiting' ? 'border-warning' : 'border-success', className)}
      role="img"
      aria-label={label}
      data-portal-state={stand.state}
    ></span>
  </Hint>
{/if}
