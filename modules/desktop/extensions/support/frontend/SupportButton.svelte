<script lang="ts">
  import { onMount } from 'svelte';
  import { Bug, ExternalLink, LifeBuoy, Pencil } from '@lucide/svelte';
  import { openBugReport } from '#core/platform/bugreport/bugReport.svelte.ts';
  import { loadEdition, type EditionStatus } from '#core/api/edition.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import InfoHint from '#design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import * as Popover from '#design/ui/popover/index.ts';
  import { hasContent, isExternal, loadFooter, type Footer } from './footer';
  import FooterDialog from './FooterDialog.svelte';

  /**
   * Links und Support - rechts in der Kopfzeile, als Knopf „Support“.
   *
   * Was im WebSuite-Frontend unten in der Statusleiste stand (Fusszeilen-Links
   * und die Support-Karte), steht hier als ein Punkt in der Kopfzeile. Die
   * Angaben gelten für die ganze Instanz; bearbeiten darf sie nur ein
   * Administrator (`can_edit`). Ist nichts eingetragen, sieht ein Nutzer den
   * Knopf gar nicht, ein Administrator mit dem Hinweis, wo man es einträgt.
   */

  let footer = $state<Footer | null>(null);
  let open = $state(false);
  let editing = $state(false);

  // Business: der Support des Herstellers aus der Lizenz - nur fuer Administratoren, sie sprechen mit ihm.
  let edition = $state<EditionStatus | null>(null);
  const staff = $derived(Boolean($currentUser?.is_staff));
  const vendor = $derived(edition?.edition === 'business' && edition.plan === 'support' ? edition.support : null);

  onMount(async () => {
    if ($currentUser?.is_staff) loadEdition().then((e) => (edition = e)).catch(() => {});
    try {
      footer = await loadFooter();
    } catch (error) {
      // Ein fehlender Knopf ist besser als eine Kopfzeile mit Fehlermeldung.
      console.error('[desktop] Links und Support laden fehlgeschlagen:', error);
    }
  });

  // Sichtbar, sobald die Angaben geladen sind - „Fehler melden“ gibt es immer.
  const sichtbar = $derived(footer !== null);
  const support = $derived(footer?.support);
  const supportZeilen = $derived(
    support
      ? ([
          [t('desktop.support.field.contact'), support.contact, null],
          [t('desktop.support.field.email'), support.email, support.email ? `mailto:${support.email}` : null],
          [t('desktop.support.field.phone'), support.phone, support.phone ? `tel:${support.phone.replace(/[^+\d]/g, '')}` : null],
          [t('desktop.support.field.hours'), support.hours, null]
        ] as const).filter(([, wert]) => wert)
      : []
  );
</script>

{#if footer && sichtbar}
  <Popover.Root bind:open>
    <Popover.Trigger
      class="text-muted-foreground hover:bg-accent hover:text-foreground data-[state=open]:bg-accent data-[state=open]:text-foreground flex h-9 shrink-0 items-center justify-center rounded-md px-2.5 text-sm font-medium transition-colors max-sm:w-9 max-sm:px-0 pointer-coarse:h-11 max-sm:pointer-coarse:w-11"
      aria-label={t('desktop.support.title')}
      title={t('desktop.support.title')}
    >
      <!-- Am Handy nur das Symbol - sonst drängt das Wort die Reiter und Symbole daneben zusammen. -->
      <LifeBuoy class="size-[18px] sm:hidden" />
      <span class="max-sm:hidden">Support</span>
    </Popover.Trigger>

    <Popover.Content align="end" sideOffset={8} class="w-[min(20rem,calc(100vw-1.5rem))] p-3">
      {#if !hasContent(footer)}
        <p class="text-muted-foreground text-sm">
          {t('desktop.support.empty')}
        </p>
      {/if}

      {#if footer.links.length}
        <nav aria-label={t('desktop.support.links')}>
          <p class="text-muted-foreground px-1 pb-1 text-xs font-medium">{t('desktop.support.links')}</p>
          <ul>
            {#each footer.links as link (link.url + link.label)}
              <li>
                <a
                  href={link.url}
                  target={isExternal(link.url) ? '_blank' : undefined}
                  rel={isExternal(link.url) ? 'noreferrer' : undefined}
                  onclick={() => (open = false)}
                  class="hover:bg-accent flex items-center gap-2 rounded-md px-2 py-1.5 text-sm"
                >
                  <span class="min-w-0 flex-1 truncate">{link.label}</span>
                  {#if isExternal(link.url)}
                    <ExternalLink class="text-muted-foreground size-3.5 shrink-0" />
                  {/if}
                </a>
              </li>
            {/each}
          </ul>
        </nav>
      {/if}

      {#if support && (support.label || supportZeilen.length || support.url)}
        <div class={footer.links.length ? 'mt-2 border-t pt-2' : ''}>
          <p class="px-1 font-medium">{support.label || 'Support'}</p>
          <p class="text-muted-foreground px-1 text-xs">{t('desktop.support.help')}</p>
          {#if supportZeilen.length}
            <dl class="mt-2 space-y-1 px-1 text-xs">
              {#each supportZeilen as [name, wert, href] (name)}
                <div class="flex gap-2">
                  <dt class="text-muted-foreground w-28 shrink-0">{name}</dt>
                  <dd class="min-w-0 break-words">
                    {#if href}<a {href} class="hover:underline">{wert}</a>{:else}{wert}{/if}
                  </dd>
                </div>
              {/each}
            </dl>
          {/if}
          {#if support.url}
            <a
              href={support.url}
              target={isExternal(support.url) ? '_blank' : undefined}
              rel={isExternal(support.url) ? 'noreferrer' : undefined}
              class="text-primary mt-2 block px-1 text-xs hover:underline"
            >
              {t('desktop.support.openPage')}
            </a>
          {/if}
        </div>
      {/if}

      {#if staff && vendor && (vendor.email || vendor.phone || vendor.reply)}
        <div class="mt-2 border-t pt-2">
          <p class="px-1 font-medium">{t('desktop.support.vendor')}</p>
          <dl class="mt-1 space-y-1 px-1 text-xs">
            {#if vendor.email}
              <div class="flex gap-2">
                <dt class="text-muted-foreground w-28 shrink-0">{t('desktop.support.field.email')}</dt>
                <dd class="min-w-0 break-words"><a href="mailto:{vendor.email}" class="hover:underline">{vendor.email}</a></dd>
              </div>
            {/if}
            {#if vendor.phone}
              <div class="flex gap-2">
                <dt class="text-muted-foreground w-28 shrink-0">{t('desktop.support.field.phone')}</dt>
                <dd class="min-w-0 break-words">{vendor.phone}</dd>
              </div>
            {/if}
            {#if vendor.reply}
              <div class="flex gap-2">
                <dt class="text-muted-foreground w-28 shrink-0">{t('desktop.support.vendor.reply')}</dt>
                <dd class="min-w-0 break-words">{vendor.reply}</dd>
              </div>
            {/if}
          </dl>
        </div>
      {/if}

      <!-- Fehler melden - der Dialog gehört dem Core (`platform/bugreport/`). -->
      <div class="flex items-center gap-1 {hasContent(footer) || (staff && vendor) ? 'mt-2 border-t pt-2' : ''}">
        <button
          type="button"
          onclick={() => {
            open = false;
            openBugReport();
          }}
          class="hover:bg-accent text-muted-foreground hover:text-foreground flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm"
        >
          <Bug class="size-4" />
          {t('bugreport.menu')}
        </button>
        <!-- Neben dem Knopf, nicht darin - ein Tooltip-Knopf im Knopf waere ungueltig. -->
        {#if staff && edition?.edition === 'business' && edition.plan === 'updates'}
          <InfoHint text={t('desktop.support.vendor.onlySupport')} />
        {/if}
      </div>

      {#if footer.can_edit}
        <div class="mt-2 border-t pt-2">
          <button
            type="button"
            onclick={() => {
              open = false;
              editing = true;
            }}
            class="hover:bg-accent text-muted-foreground hover:text-foreground flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm"
          >
            <Pencil class="size-4" />
            {t('common.edit')}
          </button>
        </div>
      {/if}
    </Popover.Content>
  </Popover.Root>

  <FooterDialog
    {footer}
    open={editing}
    onclose={() => (editing = false)}
    onsaved={(saved) => {
      footer = saved;
      editing = false;
    }}
  />
{/if}
