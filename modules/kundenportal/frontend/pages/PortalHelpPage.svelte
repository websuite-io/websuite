<!--
  Hilfe im Portal (0.6): kurz, für Menschen, die WebSuite nicht kennen - Anmelden, Anliegen, Rechnungen,
  Konto. Das „?“ in der Kopfzeile führt hierher, mit Anker je Seite (`help` in `module.ts`). Die Hilfe für
  das Team steht in der Doku (`docs/module/kunden-portal/hilfe.md`). Erweiterungen hängen eigene Abschnitte
  vor „Fragen?“ an (Platz `kundenportal.help`, etwa „Fragen für Sie“ von `kundenportal.bausteine`).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';

  onMount(() => void requireUser());

  // „Dokumente“ ist eine Erweiterung: der Abschnitt steht nur da, wenn sie an ist (Eintrag in der Seitenleiste).
  const documents = $derived(modules.sideGroups('kundenportal').some((g) => g.items.some((i) => i.href === '/kundenportal/dokumente')));

  const base = [
    { id: 'anmelden', title: 'kundenportal.help.login.title', texts: ['kundenportal.help.login.text', 'kundenportal.help.login.twoFactor'] },
    { id: 'anliegen', title: 'kundenportal.help.requests.title', texts: ['kundenportal.help.requests.text', 'kundenportal.help.requests.new'] },
    { id: 'rechnungen', title: 'kundenportal.help.invoices.title', texts: ['kundenportal.help.invoices.text'] },
    { id: 'dokumente', title: 'kundenportal.help.documents.title', texts: ['kundenportal.help.documents.text', 'kundenportal.help.documents.upload'] },
    { id: 'konto', title: 'kundenportal.help.account.title', texts: ['kundenportal.help.account.text'] },
    { id: 'fragen', title: 'kundenportal.help.contact.title', texts: ['kundenportal.help.contact.text'] }
  ];
  const sections = $derived(base.filter((section) => section.id !== 'dokumente' || documents));
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.help.title')}</h1>
    {#each sections as section (section.id)}
      {#if section.id === 'fragen'}<Contributions name="kundenportal.help" />{/if}
      <section id={section.id} class="scroll-mt-20 space-y-3" aria-labelledby="hilfe-{section.id}">
        <h2 id="hilfe-{section.id}" class="text-lg font-semibold tracking-tight">{t(section.title)}</h2>
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          {#each section.texts as text (text)}<p class="max-w-prose text-sm leading-relaxed">{t(text)}</p>{/each}
        </div>
      </section>
    {/each}
  </div>
</PageShell>
