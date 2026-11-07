<script lang="ts">
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { CircleHelp } from '@lucide/svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';

  /**
   * „Hilfe zu dieser Seite“ als Eintrag im Konto-Menü (vorher ein „?“ in der Kopfzeile - zu viele
   * Symbole nebeneinander). Core 1.3.8, Hilfe-Verweis je Modul: öffnet die Nutzer-Hilfe zur Seite, die
   * das Modul mit `help` anmeldet, in der App, die die Doku zeigt (`docsViewer`). Ohne beides fehlt
   * der Eintrag - der Core nennt kein Modul beim Namen. Beginnt der Eintrag mit `/`, ist er eine Seite der
   * App selbst (etwa die Hilfe eines Portals, dessen Kunden die Doku nicht erreichen) - dann führt er
   * direkt dorthin, auch ohne Doku-App. Auf dieser Seite selbst fehlt er.
   */
  const viewer = $derived(modules.all.find((m) => m.docsViewer));
  const help = $derived(modules.helpFor(page.url.pathname));
  const href = $derived.by(() => {
    if (!help) return null;
    if (help.startsWith('/') && !help.startsWith('//')) return help.split('#')[0] === page.url.pathname ? null : help;
    return viewer ? `${viewer.href}?seite=${encodeURIComponent(help)}` : null;
  });
</script>

{#if href}
  <DropdownMenu.Item onclick={() => goto(href)}>
    {#snippet children()}
      <CircleHelp class="mr-2 h-4 w-4" />
      {t('shell.help')}
    {/snippet}
  </DropdownMenu.Item>
{/if}
