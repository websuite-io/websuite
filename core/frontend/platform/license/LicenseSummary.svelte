<script lang="ts">
  import { onMount } from 'svelte';
  import { TriangleAlert } from '@lucide/svelte';
  import { loadLicense } from '#core/api/license.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LICENSE_POINTS } from './summary';

  /** Die Punkte der Kurzfassung: Symbol, Überschrift, ein Satz - in einer Vorabversion zuerst die Warnung. */
  let channel = $state('');
  onMount(() => {
    loadLicense().then(
      (status) => (channel = status.channel ?? ''),
      () => {}
    );
  });
</script>

<ul class="space-y-4">
  {#if channel}
    <li class="flex gap-3">
      <span class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-warning/15 text-warning">
        <TriangleAlert size={16} />
      </span>
      <div class="space-y-0.5">
        <h3 class="text-sm font-medium">{t('license.points.prerelease.title')}</h3>
        <p class="text-sm text-muted-foreground">{t('license.points.prerelease.text')}</p>
      </div>
    </li>
  {/if}
  {#each LICENSE_POINTS as point (point.id)}
    <li class="flex gap-3">
      <span class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
        <point.icon size={16} />
      </span>
      <div class="space-y-0.5">
        <h3 class="text-sm font-medium">{t(`license.points.${point.id}.title`)}</h3>
        <p class="text-sm text-muted-foreground">{t(`license.points.${point.id}.text`)}</p>
      </div>
    </li>
  {/each}
</ul>
<p class="mt-4 text-xs text-muted-foreground">{t('license.summary.footnote')}</p>
