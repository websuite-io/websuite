<script lang="ts">
  import { onMount } from 'svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { modules as registry } from '#core/shell/registry.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import * as Collapsible from '#core/design/ui/collapsible/index.ts';
  import { Puzzle, Box, ChevronDown, ExternalLink } from '@lucide/svelte';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { frontendVersions, loadInfo, type PlatformInfo } from '#core/api/info.ts';
  import { t, inLanguage } from '#core/i18n/i18n.svelte.ts';
  import { BRAND, CORE_NAME } from '#core/design/brand/brand.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Sparkles } from '@lucide/svelte';
  import { showLatest } from './whatsNewState.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import EditionSettings from './EditionSettings.svelte';

  /**
   * Was auf diesem Server läuft: Core (modulstack.app), Produkt, Module, Erweiterungen.
   * Oben steht die Marke (WebSuite), beim Core der Core mit seiner Version.
   *
   * Die Zahlen kommen vom Server, aus dem, was beim Start wirklich geladen und
   * gegen `requires_core` geprüft wurde - nicht aus dem Frontend, das nur weiß,
   * was sich bei ihm angemeldet hat.
   */

  let info = $state<PlatformInfo | null>(null);
  let error = $state('');

  onMount(async () => {
    try {
      info = await loadInfo();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  /** Das Symbol, mit dem sich das Modul im App-Menü zeigt - wenn es eins angemeldet hat. */
  function moduleIcon(name: string) {
    return icon(registry.find(name)?.icon);
  }

  function labelOf(name: string): string {
    return info?.modules.find((m) => m.name === name)?.label ?? name;
  }

  const frontend = frontendVersions();
  /** Die technischen Angaben sind zugeklappt - die meisten brauchen sie nie. */
  let showTech = $state(false);

  /** „braucht Core {version}" - geteilt, damit die Version als Code dasteht. */
  let requiresCore = $derived(t('settings.info.requiresCore').split('{version}'));

  /** Webseiten von App und Core - nur Webadressen (`safeWebUrl`), sonst kein Link. */
  let productSite = $derived(safeWebUrl(info?.product.homepage));
  let coreSite = $derived(safeWebUrl(info?.core.homepage));
  let extensionCount = $derived(info?.modules.reduce((n, m) => n + m.extensions.length, 0) ?? 0);
</script>

<div class="space-y-8">
  {#if error}
    <Alert variant="destructive"><AlertDescription>{t('settings.info.loadError', { error })}</AlertDescription></Alert>
  {:else if !info}
    <div class="space-y-3"><Skeleton class="h-24 w-full" /><Skeleton class="h-40 w-full" /></div>
  {:else}
    <!-- Ein Block für alles über diese Installation: Version, Updates des Servers und der Module,
         darunter zugeklappt die technischen Details samt geladener Module (23.10.2026). -->
    <SettingsSection title={BRAND.name}>
      <div class="space-y-4 text-sm">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-muted-foreground">{t('settings.info.version')}</span>
          <!-- Die eigene Version der App (`product.json`); ohne sie die des Core. Der Core steht
               in den technischen Details. -->
          <!-- Name und Version führen auf die Webseite der App (`homepage` in product.json). -->
          {#if productSite}
            <a href={productSite} target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 font-mono font-semibold hover:underline">
              {info.product.version || info.core.release || info.core.version}<ExternalLink size={12} class="text-muted-foreground" />
            </a>
          {:else}
            <span class="font-mono font-semibold">{info.product.version || info.core.release || info.core.version}</span>
          {/if}
          {#if info.product.stage === 'beta' || info.product.stage === 'alpha'}
            <Badge variant={info.product.stage === 'alpha' ? 'destructive' : 'warning'}>{t(`settings.info.stage.${info.product.stage}`)}</Badge>
          {:else if info.channel}<Badge variant="outline">{info.channel}</Badge>{/if}
          <Button variant="ghost" size="sm" class="ml-auto" onclick={() => showLatest()}>
            <Sparkles size={14} class="mr-1" />{t('whatsnew.open')}
          </Button>
        </div>

        {#if $currentUser?.is_staff}
          {#if registry.isAvailable('core.updates')}
            <!-- Updates aus der App - Erweiterung des Core `core.updates`; aus heißt: kein Abschnitt. -->
            <div class="space-y-4 border-t pt-4">
              <Contributions name="core.settings.updates" props={{ embedded: true }} />
            </div>
          {/if}
          <div class="border-t pt-4">
            <!-- Updates der Module - der Store füllt den Platz (Einzel-Updates, Core 1.3.2). -->
            <Contributions name="updates.packages" props={{ embedded: true }} />
          </div>
        {/if}

        <Collapsible.Root bind:open={showTech} class="border-t pt-4">
          <Collapsible.Trigger class="flex items-center gap-1.5 text-muted-foreground transition-colors hover:text-foreground">
            <ChevronDown size={16} class="transition-transform duration-200 {showTech ? 'rotate-180' : ''}" />
            {t('settings.info.technical')}
          </Collapsible.Trigger>
          <Collapsible.Content
            class="overflow-hidden data-[state=closed]:animate-collapsible-up data-[state=open]:animate-collapsible-down motion-reduce:animate-none"
          >
            <div class="space-y-4 pt-4">
            <dl class="grid gap-x-8 gap-y-2 sm:grid-cols-[auto_1fr]">
              <!-- Der Baukasten, auf dem das Produkt läuft - und unter welchem Namen das Produkt
                   im Code steht (`products/<name>`). -->
              <dt class="text-muted-foreground">{t('settings.info.core')}</dt>
              <dd>
                {#if coreSite}
                  <a href={coreSite} target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 hover:underline">
                    <span class="font-sans">{CORE_NAME}</span> <span class="font-mono">{info.core.release ?? info.core.version}</span><ExternalLink size={12} class="text-muted-foreground" />
                  </a>
                {:else}
                  <span class="font-sans">{CORE_NAME}</span> <span class="font-mono">{info.core.release ?? info.core.version}</span>
                {/if}
              </dd>
              <dt class="text-muted-foreground">{t('settings.info.product')}</dt>
              <dd class="font-mono">{info.product.name}</dd>
              <dt class="text-muted-foreground">{t('settings.info.modules')}</dt>
              <dd>{t('settings.info.installed', { count: info.modules.length })} · {t('settings.info.extensions')}: {extensionCount === 0 ? t('settings.info.none') : extensionCount}</dd>
              <dt class="text-muted-foreground">Svelte</dt>
              <dd class="font-mono">{frontend.svelte}</dd>
              <dt class="text-muted-foreground">SvelteKit</dt>
              <dd class="font-mono">{frontend.kit}</dd>
              <dt class="text-muted-foreground">Vite</dt>
              <dd class="font-mono">{frontend.vite}</dd>
              <!-- Der Rust-Teil des Core: ohne ihn läuft alles in Python, nur langsamer. -->
              {#if info.runtime.native}
                <dt class="text-muted-foreground">{t('settings.info.native')}</dt>
                <dd class="font-mono">
                  {#if info.runtime.native.available}{info.runtime.native.version}
                  {:else if !info.runtime.native.enabled}<span class="font-sans">{t('settings.info.nativeOff')}</span>
                  {:else}<span class="font-sans">{t('settings.info.nativeMissing')}</span>{/if}
                </dd>
              {/if}
              <dt class="text-muted-foreground">Node.js</dt>
              <dd class="font-mono">
                {info.runtime.node ?? t('settings.info.none')}
                {#if frontend.node && frontend.node !== info.runtime.node}
                  <span class="text-muted-foreground">· {t('settings.info.builtWith', { version: frontend.node })}</span>
                {/if}
              </dd>
              <dt class="text-muted-foreground">Django</dt>
              <dd class="font-mono">{info.runtime.django}</dd>
              <dt class="text-muted-foreground">Python</dt>
              <dd class="font-mono">{info.runtime.python}</dd>
              <dt class="text-muted-foreground">{t('settings.info.database')}</dt>
              <dd class="font-mono">{info.runtime.database}</dd>
            </dl>
            <ul class="divide-y rounded-md border">
        {#each info.modules as mod (mod.name)}
          {@const Icon = moduleIcon(mod.name)}
          <li class="px-4 py-3">
            <div class="flex flex-wrap items-center gap-3">
              <span class="flex size-8 items-center justify-center rounded-md border bg-muted text-muted-foreground">
                <Icon size={16} />
              </span>
              <div class="min-w-0 flex-1">
                <p class="font-medium">{inLanguage(mod, 'label')} <span class="font-mono text-xs text-muted-foreground">{mod.name}</span></p>
                <p class="text-xs text-muted-foreground">
                  {requiresCore[0]}<span class="font-mono">{mod.requires_core}</span>{requiresCore[1] ?? ''}
                  {#if mod.depends_on.length}
                    {t('settings.info.dependsOn', { modules: mod.depends_on.map(labelOf).join(', ') })}
                  {/if}
                  {#if mod.tested_core}· {t('settings.info.testedCore', { version: mod.tested_core })}{/if}
                </p>
              </div>
              {#if mod.untested}
                <Hint text={t('settings.info.untestedHint', { version: mod.tested_core ?? '' })}>
                  <Badge variant="warning">{t('settings.info.untested')}</Badge>
                </Hint>
              {/if}
              {#if mod.stage === 'beta' || mod.stage === 'alpha'}
                <Badge variant={mod.stage === 'alpha' ? 'destructive' : 'warning'}>{t(`settings.info.stage.${mod.stage}`)}</Badge>
              {/if}
              <Badge variant="outline" class="font-mono">{mod.version}</Badge>
            </div>

            {#if mod.extensions.length}
              <ul class="mt-3 space-y-1.5 sm:ml-11">
                {#each mod.extensions as ext (ext.name)}
                  <li class="flex items-center gap-2 text-sm">
                    <Puzzle size={14} class="text-muted-foreground" />
                    <span class="flex-1">{inLanguage(ext, 'label') || ext.name} <span class="font-mono text-xs text-muted-foreground">{ext.name}</span></span>
                    {#if ext.error}
                      <Badge variant="destructive">{t('settings.info.extensionUnreadable')}</Badge>
                    {:else}
                      {#if ext.stage === 'beta' || ext.stage === 'alpha'}
                        <Badge variant={ext.stage === 'alpha' ? 'destructive' : 'warning'}>{t(`settings.info.stage.${ext.stage}`)}</Badge>
                      {/if}
                      <Badge variant="outline" class="font-mono">{ext.version}</Badge>
                    {/if}
                  </li>
                {/each}
              </ul>
            {:else}
              <p class="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground sm:ml-11">
                <Box size={12} /> {t('settings.info.noExtensions')}
              </p>
            {/if}
          </li>
        {/each}
      </ul>
            </div>
          </Collapsible.Content>
        </Collapsible.Root>
      </div>
    </SettingsSection>

    <!-- Community oder Business, Schlüssel eintragen (Plan: docs/roadmap/v1-3/editionen.md). -->
    <EditionSettings />
  {/if}
</div>
