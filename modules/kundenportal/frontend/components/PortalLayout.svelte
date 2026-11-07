<!--
  Der Rahmen des Portals: links Übersicht, Anliegen und was Erweiterungen anmelden (Leistungen,
  Rechnungen - `sideGroups.kundenportal` im Eintrag). Das Konto steht im Menü oben rechts
  (`accountHref` im Eintrag des Moduls). Gewünscht am 25.10.2026:
  zwischen den Bereichen springen, die Übersicht zeigt von jedem nur die ersten.
-->
<script lang="ts">
  import type { Snippet } from 'svelte';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Eye, KeyRound, LayoutDashboard, MessageSquare, UsersRound } from '@lucide/svelte';
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { refreshBrand } from '#core/design/brand/brandState.svelte.ts';
  import { endPreview, loadPortalContact, loadTickets } from '../lib/api';
  import { canManage, canWrite, refreshPortalMe } from '../lib/access.svelte';
  import { newRequest } from '../lib/newRequest.svelte';
  import { isPreview, organizationHref } from '../lib/preview';
  import type { PortalContactCard } from '../types';
  import ContactCard from './ContactCard.svelte';
  import NewRequestSheet from './NewRequestSheet.svelte';

  let { children }: { children: Snippet } = $props();

  const REGISTER = '/kundenportal/registrieren';

  let organization = $state('');
  /** In der Kundenansicht: die Organisation im CRM, zu der „Ansicht beenden“ zurückführt. */
  let organizationId = $state('');
  /** Anliegen mit Neuem vom Team - die Zahl am Eintrag, neu gezählt bei jedem Seitenwechsel. */
  let unread = $state<number | null>(null);
  /** „Ihr Ansprechpartner“ (0.5) unten in der Seitenleiste - `null`, wenn keiner eingestellt ist. */
  let contact = $state<PortalContactCard | null>(null);
  /** Das Team sieht das Portal wie der Kunde (Kunden-Portal 0.5) - nur lesen. */
  const preview = $derived(isPreview($currentUser));
  /**
   * Die Seite hinter dem Einladungslink (Stufe 2) ist ohne Anmeldung - ohne Seitenleiste und ohne
   * Abfragen ans Portal, die ein Abgemeldeter ohnehin nicht bekäme.
   */
  const bare = $derived(page.url.pathname === REGISTER || page.url.pathname.startsWith(REGISTER + '/'));

  // Verlangt das Unternehmen inzwischen einen zweiten Faktor (Core 1.3.8), richtet ihn die
  // Anmeldeseite ein - der Server lässt bis dahin nichts anderes durch.
  $effect(() => {
    if (!bare && $currentUser?.two_factor?.setup_required) void goto('/login?portal', { replace: true });
  });

  // Wer bin ich, was darf ich (Kunden-Portal 0.5) - für alle Seiten (`lib/access.svelte.ts`).
  onMount(() => {
    // Das Aussehen des Unternehmens dieses Zugangs (Core 1.3.5, Stufe 4) - nach dem Anmelden neu gefragt,
    // die Anmeldeseite kannte nur die Adresse.
    if (!preview && !bare) void refreshBrand(true);
    if (!preview && !bare) {
      void refreshPortalMe().then((me) => (organization = me?.organization?.name ?? ''));
      loadPortalContact().then((found) => (contact = found)).catch(() => {});
    }
  });
  $effect(() => {
    void page.url.pathname;
    if (bare) return;
    loadTickets().then((tickets) => (unread = tickets.filter((ticket) => ticket.unread).length)).catch(() => {});
    // In der Kundenansicht bei jedem Seitenwechsel: öffnet man in einem anderen Tab eine andere
    // Organisation, ersetzt sie diese - das Banner sagt dann, wessen Portal man jetzt sieht.
    if (preview) {
      void refreshPortalMe().then((me) => {
        organization = me?.organization?.name ?? '';
        organizationId = me?.organization?.id ?? '';
      });
      // Der Ansprechpartner gehört zur Organisation - mit ihr wechselt er.
      loadPortalContact().then((found) => (contact = found)).catch(() => (contact = null));
    }
  });

  /** „Ansicht beenden“: die Vorschau endet am Server; der Tab schließt sich oder geht zur Organisation zurück. */
  async function endView() {
    await endPreview().catch(() => {});
    if (window.opener) window.close();
    else window.location.assign(organizationHref(organizationId));
  }

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'overview', label: t('kundenportal.portal.overview'), href: '/kundenportal', icon: LayoutDashboard },
        { id: 'requests', label: t('kundenportal.portal.requests'), href: '/kundenportal/anliegen', icon: MessageSquare, count: unread },
        ...modules.sideGroups('kundenportal').flatMap((group) => group.items),
        // Zugänge verwalten (0.5) - nur für Portal-Admins und wer es darf.
        ...(canManage() ? [{ id: 'zugaenge', label: t('kundenportal.access.title'), href: '/kundenportal/zugaenge', icon: UsersRound }] : [])
      ]
    }
  ]);

  /**
   * Ein Anliegen gehört zu „Anliegen“, ein Projekt (`/kundenportal/projekt/<id>`) zu „Leistungen“ -
   * dort stehen die Projekte seit 25.10.2026 -, eine Leistung (`/kundenportal/leistungen/<id>`) über den
   * Präfix ebenso; sonst gewinnt der längste passende Pfad.
   */
  const activeId = $derived.by(() => {
    const path = page.url.pathname;
    if (path.startsWith('/kundenportal/ticket/')) return 'requests';
    let best: { id: string; length: number } | null = null;
    for (const item of groups.flatMap((group) => group.items)) {
      const href = item.href;
      const hit = path === href || path.startsWith(href + '/') || (item.id === 'leistungen' && path.startsWith('/kundenportal/projekt/'));
      if (hit && href !== '/kundenportal' && (!best || href.length > best.length)) best = { id: item.id, length: href.length };
    }
    return best?.id ?? 'overview';
  });
</script>

{#if bare}
  {@render children()}
{:else}
<!-- Titel kurz, der Name der Firma klein darunter - lang abgeschnitten wäre er nicht lesbar. -->
<!-- „Ihr Ansprechpartner“ unten in der Leiste, am Handy am Ende der Seite (gewünscht am 26.10.2026). -->
{#snippet contactCard()}{#if contact}<ContactCard {contact} />{/if}{/snippet}
<AppSidebarLayout title={t('kundenportal.portal.portal')} {groups} {activeId} footer={contact ? contactCard : undefined}>
  {#snippet meta()}{#if organization}<span class="truncate" title={organization}>{organization}</span>{/if}{/snippet}
  <!-- Solange der Kunde nur über den Anmeldelink hereinkommt, auf jeder Seite (gewünscht am
       25.10.2026) - auf der Kontoseite nicht, dort steht das Formular. -->
  {#if preview}
    <!-- Kundenansicht des Teams: wessen Portal man sieht, und der Weg hinaus. -->
    <div class="mb-8">
      <Alert variant="info" class="items-center">
        <Eye />
        <div class="flex flex-wrap items-center justify-between gap-2">
          <AlertTitle>{organization ? t('kundenportal.preview.banner', { organization }) : t('kundenportal.preview.bannerShort')}</AlertTitle>
          <Button size="sm" variant="outline" onclick={endView}>{t('kundenportal.preview.end')}</Button>
        </div>
      </Alert>
    </div>
  {:else if $currentUser?.password_set === false && !page.url.pathname.startsWith('/kundenportal/konto')}
    <div class="mb-8">
      <Alert>
        <KeyRound />
        <AlertTitle>{t('kundenportal.portal.noPassword.title')}</AlertTitle>
        <AlertDescription class="flex flex-wrap items-center justify-between gap-2">
          <span>{t('kundenportal.portal.noPassword.text')}</span>
          <Button size="sm" variant="outline" class="no-underline" href="/kundenportal/konto">{t('kundenportal.portal.noPassword.action')}</Button>
        </AlertDescription>
      </Alert>
    </div>
  {/if}
  {@render children()}
</AppSidebarLayout>
<!-- Unten rechts auf jeder Seite des Portals, was Erweiterungen dort anbieten - etwa den Chat
     „Fragen Sie uns“ der KI (`kundenportal.ki`). Nicht in der Kundenansicht des Teams. -->
{#if !preview}
  <div class="pointer-events-none fixed right-4 bottom-4 z-40 flex flex-col items-end gap-2 *:pointer-events-auto">
    <Contributions name="kundenportal.portal.assist" />
  </div>
  <!-- „Neues Anliegen“ von überall, vorbelegt (`openNewRequest` in `public/`) - nur, wer schreiben darf. -->
  {#if canWrite()}<NewRequestSheet bind:open={newRequest.open} prefill={newRequest.prefill} />{/if}
{/if}
{/if}
