<!--
  Abschnitt „Fragen für Sie“ auf der Hilfeseite des Portals (Platz `kundenportal.help`) - wie die übrigen
  Abschnitte, und nur, wenn es für diesen Zugang Fragen gibt (wie der Eintrag in der Seitenleiste).
-->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { hasQuestions } from './nav.svelte';
</script>

{#if hasQuestions()}
<section id="fragen-fuer-sie" class="scroll-mt-20 space-y-3" aria-labelledby="hilfe-fragen-fuer-sie">
  <h2 id="hilfe-fragen-fuer-sie" class="text-lg font-semibold tracking-tight">{t('kundenportal.bausteine.title')}</h2>
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <p class="max-w-prose text-sm leading-relaxed">{t('kundenportal.bausteine.help.text')}</p>
    <p class="max-w-prose text-sm leading-relaxed">{t('kundenportal.bausteine.help.send')}</p>
  </div>
</section>
{/if}
