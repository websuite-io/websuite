<script lang="ts">
  import { onMount } from 'svelte';
  import { FlaskConical } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { getInfo } from '../api';

  /**
   * Der Hinweis in der Kopfzeile (Steckplatz `header-start`): „Demo – Daten werden nachts
   * zurückgesetzt“. Er erscheint nur auf einer Demo-Instanz; sonst bleibt der Platz leer.
   */
  let info = $state<{ demo: boolean; nightly?: boolean } | null>(null);

  onMount(async () => {
    try {
      info = await getInfo();
    } catch {
      info = null;
    }
  });

  const text = $derived(info?.nightly ? t('demo.banner') : t('demo.bannerNoReset'));
</script>

{#if info?.demo && $currentUser}
  <Hint text={text}>
    <span class="inline-flex h-8 items-center gap-1.5 rounded-md border border-warning/40 bg-warning/10 px-2 text-xs font-medium text-foreground">
      <FlaskConical size={14} class="shrink-0 text-warning" />
      <span class="hidden sm:inline">{text}</span>
      <span class="sm:hidden">{t('demo.bannerShort')}</span>
    </span>
  </Hint>
{/if}
