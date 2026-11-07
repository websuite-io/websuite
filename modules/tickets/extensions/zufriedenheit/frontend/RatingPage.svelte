<script lang="ts" module>
  import { formatNumber } from '#core/design/numbers.ts';
  /** Das Geheimnis über ein Neuzeichnen hinweg - nachdem es aus der Adresse genommen ist. */
  let kept = '';
</script>

<script lang="ts">
  import { onMount } from 'svelte';
  import { replaceState } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { checkLink, rateByLink, type LinkState } from './api';
  import RatingForm from './RatingForm.svelte';

  /**
   * Die Bewertung aus der Mail - ohne Anmeldung (`public` in `register()`). Das Geheimnis steht hinter `#`
   * (kommt in kein Protokoll) und geht nur im Rumpf an den Server; danach verschwindet es aus der Adresse.
   */
  let token = '';
  let found = $state<LinkState | null>(null);
  let done = $state(false);

  onMount(async () => {
    try {
      token = decodeURIComponent(window.location.hash.slice(1)) || kept;
    } catch {
      token = kept;
    }
    kept = token;
    // Flach ersetzen (SvelteKit), damit die Seite nicht neu lädt und das Geheimnis aus der Adresse ist.
    if (token && window.location.hash) replaceState(window.location.pathname, {});
    found = token ? await checkLink(token).catch(() => ({ state: 'invalid' as const })) : { state: 'invalid' };
  });

  async function send(score: number, comment: string) {
    try {
      await rateByLink(token, score, comment);
      done = true;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<main class="mx-auto flex min-h-[70vh] w-full max-w-md flex-col justify-center px-4">
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h1 class="text-2xl font-bold tracking-tight">{t('tickets.zufriedenheit.title')}</h1>
    {#if found === null}
      <p class="text-sm text-muted-foreground">{t('tickets.zufriedenheit.loading')}</p>
    {:else if done}
      <p class="text-sm">{t('tickets.zufriedenheit.thanks')}</p>
    {:else if found.state === 'open'}
      <p class="text-sm text-muted-foreground">{t('tickets.zufriedenheit.request', { number: formatNumber(found.number), title: found.title ?? '' })}</p>
      <RatingForm id="link-rating" onsubmit={send} />
    {:else if found.state === 'rated'}
      <p class="text-sm">{t('tickets.zufriedenheit.rated')}</p>
    {:else}
      <p class="text-sm">{t('tickets.zufriedenheit.invalid')}</p>
    {/if}
  </section>
</main>
