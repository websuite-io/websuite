<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { onMount } from 'svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
  import { csrfToken } from '#core/api/csrf.ts';
  import { getFooter, type FooterSettings } from '#modules/libreworkspace/frontend/ws/api/client.ts';

  /**
   * Der Footer aus WebSuite: In modulstack.app stehen Links und Support im
   * Desktop („Support“ rechts in der Kopfzeile). Hier lassen sich die Werte,
   * die in Libre Workspace eingetragen sind, einmal dorthin übernehmen.
   *
   * Über die HTTP-Schnittstelle des Desktops (`/api/desktop/footer`), nicht über
   * seinen Code - die Module kennen einander nicht.
   */
  let lw = $state<FooterSettings | null>(null);
  let error = $state('');
  let busy = $state(false);

  onMount(async () => {
    try {
      lw = await getFooter();
    } catch (e) {
      error = e instanceof Error ? t(e.message) : String(e);
    }
  });

  async function takeOver() {
    if (!lw) return;
    busy = true;
    try {
      const response = await apiFetch('/api/desktop/footer', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify({ links: lw.links, support: lw.support })
      });
      const parsed = await readJson(response);
      if (response.status === 404) throw new Error(t('libreworkspace.footer.noDesktop'));
      if (!response.ok) throw new Error(failureMessage(response, parsed));
      toast.success(t('libreworkspace.footer.done'), { description: t('libreworkspace.footer.doneHint') });
    } catch (e) {
      toast.error(t('libreworkspace.footer.failed'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      busy = false;
    }
  }
</script>

<div class="max-w-xl space-y-4 text-sm">
  <p class="text-muted-foreground">{t('libreworkspace.ui.dieWerteAusLibreWorkspace')}</p>
  {#if error}<Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>{/if}
  {#if lw}
    <div class="rounded-lg border bg-card p-3">
      <p class="font-medium">Links</p>
      {#if lw.links.length}
        <ul class="mt-1 space-y-0.5">
          {#each lw.links as link (link.url + link.label)}<li>{link.label} <span class="text-muted-foreground">– {link.url}</span></li>{/each}
        </ul>
      {:else}<p class="text-muted-foreground">{t('libreworkspace.ws.footer.none')}</p>{/if}
      <p class="mt-3 font-medium">Support</p>
      <dl class="mt-1 grid grid-cols-[8rem_1fr] gap-x-2 gap-y-0.5">
        {#each [[t('libreworkspace.ws.tile.name'), lw.support.label], [t('libreworkspace.ws.footer.contact'), lw.support.contact], [t('libreworkspace.ws.users.mail'), lw.support.email], [t('libreworkspace.ws.footer.phone'), lw.support.phone], [t('libreworkspace.ws.footer.hours'), lw.support.hours], [t('libreworkspace.ws.footer.page'), lw.support.url]] as [name, wert] (name)}

          <dt class="text-muted-foreground">{name}</dt><dd>{wert || '–'}</dd>
        {/each}
      </dl>
    </div>
    <Button onclick={takeOver} disabled={busy}>{busy ? t('libreworkspace.footer.busy') : t('libreworkspace.footer.action')}</Button>
    <p class="text-xs text-muted-foreground">{t('libreworkspace.ui.ersetztWasImDesktopSteht')}</p>
  {:else if !error}
    <p class="text-muted-foreground">{t('libreworkspace.ui.laedt')}</p>
  {/if}
</div>
