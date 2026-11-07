<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import ErrorPanel from '#core/shell/ErrorPanel.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Die Übersicht: was es gibt, nicht was darin steht.
   *
   * Vorher war diese Adresse die Skriptliste, während `/scripts` ein
   * Weiterleiten hierher war - genau verkehrt herum. Jetzt steht die Liste unter
   * `/scripts`, wo sie hingehört, und hier steht die Plattform.
   *
   * Diese Seite kennt **kein** Modul. Was sie zeigt, kommt aus der Registry; ein
   * Plugin erscheint hier, sobald es sich angemeldet hat, und niemand fasst dafür
   * diese Datei an. Das ist die Probe darauf, dass die Registry trägt.
   *
   * **Der Steckplatz `home`** (seit Core 1.0.1): meldet ein System-Modul eine
   * Startseite an - das Dashboard -, steht hier deren Komponente. Sonst der
   * schlichte Ersatz unten: die Apps als Karten. Eine App ohne Dashboard-Modul
   * bleibt so bedienbar.
   */

  let loading = $state(true);
  const home = $derived(modules.slot('home'));

  onMount(async () => {
    // Der Wächter, den jede Seite hinter der Anmeldung hat. Ohne ihn stünde hier
    // für einen nicht angemeldeten Besucher eine leere Übersicht statt der
    // Anmeldeseite - und zwar still, weil es keine Daten zu laden gibt, an denen
    // es auffiele.
    if (!(await requireUser())) return;
    loading = false;
  });
</script>

<svelte:head>
  <title>{t('shell.dashboard.pageTitle')}</title>
</svelte:head>

{#if home && !loading}
  {#await home()}
    <PageShell><Skeleton class="h-64 w-full" /></PageShell>
  {:then { default: Home }}
    <Home />
  {:catch error}
    <ErrorPanel title={t('shell.dashboard.loadFailed')} message={error?.message ?? String(error)} />
  {/await}
{:else}
<PageShell class="space-y-8">
  <div class="space-y-1">
    <h1 class="text-2xl font-bold tracking-tight">{t('shell.overview')}</h1>
    <p class="text-muted-foreground">{t('shell.dashboard.subtitle')}</p>
  </div>

  {#if loading}
    <div class="flex min-h-[400px] items-center justify-center">
      <div class="border-muted border-t-primary h-12 w-12 animate-spin rounded-full border-4"></div>
    </div>
  {:else if modules.all.length === 0}
    <Card>
      <CardHeader class="pb-4 text-center">
        <CardTitle>{t('shell.dashboard.empty.title')}</CardTitle>
        <CardDescription>
          {t('shell.dashboard.empty.text')}
        </CardDescription>
      </CardHeader>
    </Card>
  {:else}
    <div class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
      {#each modules.all as entry (entry.id)}
        {@const Icon = icon(entry.icon)}
        <!-- Die ganze Karte ist der Weg hinein. Dasselbe Muster wie in der
             Skriptliste: ein ausgedehnter Überzug statt einem <a> um alles,
             damit Knöpfe darin nicht in einem Link verschachtelt sitzen. -->
        <Card
          class="group focus-within:ring-ring relative flex flex-col transition-shadow focus-within:ring-2 hover:shadow-md"
        >
          <a
            href={entry.href}
            class="absolute inset-0 rounded-lg outline-hidden"
            aria-label={t('ui.openNamed', { name: entry.label })}
          ></a>

          <CardHeader>
            <div class="flex items-center gap-3">
              <span
                class="bg-muted text-muted-foreground group-hover:bg-primary group-hover:text-primary-foreground flex size-10 shrink-0 items-center justify-center rounded-lg transition-colors"
              >
                <Icon class="size-5" />
              </span>
              <CardTitle class="text-lg leading-snug">{entry.label}</CardTitle>
            </div>
            {#if entry.description}
              <CardDescription class="mt-2 text-sm">{t(entry.description)}</CardDescription>
            {/if}
          </CardHeader>

          {#if entry.children?.length}
            <CardContent class="relative z-10 mt-auto">
              <!-- Über dem Überzug: ein Untereintrag soll dorthin führen und
                   nicht auf die Startseite des Moduls. -->
              <div class="flex flex-wrap gap-x-4 gap-y-1">
                {#each entry.children as kind (kind.href)}
                  <a
                    href={kind.href}
                    class="text-muted-foreground hover:text-foreground text-sm underline-offset-4 hover:underline"
                  >
                    {t(kind.label)}
                  </a>
                {/each}
              </div>
            </CardContent>
          {/if}
        </Card>
      {/each}
    </div>
  {/if}
</PageShell>
{/if}
