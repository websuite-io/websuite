<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { STORE_KINDS, type SourcedItem, type StoreTaskState } from '#core/shell/store.ts';
  import ProgressBar from './ProgressBar.svelte';
  import { Check, Lock, LoaderCircle } from '@lucide/svelte';
  import StoreIcon from './StoreIcon.svelte';
  import { TONE, actionLabel, originLabel } from '../lib/look';

  /**
   * Eine Karte im Raster: Symbol, Name, Art, ein Satz, Zustand. Die ganze Karte
   * öffnet das Detailblatt; der Knopf handelt direkt.
   */
  let {
    item,
    canManage,
    onopen,
    onaction,
    ontoggle,
    progress
  }: {
    item: SourcedItem;
    canManage: boolean;
    onopen: () => void;
    onaction: () => void;
    /** Ein- und ausschalten - bei Modulen, die das Produkt mitbringt. */
    ontoggle?: (enabled: boolean) => void;
    /** Läuft gerade eine Installation - dann Balken und Schritt statt Knopf. */
    progress?: StoreTaskState;
  } = $props();

  const acting = $derived(canManage && (item.state === 'available' || item.state === 'update'));
</script>

<article
  class="group/card relative flex h-full flex-col overflow-hidden rounded-2xl border bg-card p-4 shadow-xs transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md"
  style="--tone: {TONE[item.kind]}"
>
  <span
    class="pointer-events-none absolute -top-16 -right-12 size-40 rounded-full opacity-0 blur-3xl transition-opacity duration-300 group-hover/card:opacity-[0.16]"
    style="background: var(--tone)"
    aria-hidden="true"
  ></span>

  <button
    type="button"
    onclick={onopen}
    class="absolute inset-0 z-0 rounded-[inherit] focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none focus-visible:ring-inset"
    aria-label={t('store.card.details', { name: item.label })}
  ></button>

  <!-- Der Inhalt liegt über der Klickfläche, fängt aber keine Klicks - sonst
       öffnete ein Klick auf den Titel das Blatt nicht. Nur der Knopf handelt. -->
  <div class="pointer-events-none relative flex items-start gap-3">
    <StoreIcon {item} />
    <div class="min-w-0 flex-1">
      <div class="flex min-w-0 items-center gap-1.5">
        <h3 class="truncate font-semibold tracking-tight">{item.label}</h3>
        {#if item.stage === 'beta'}<Badge variant="warning" class="shrink-0">Beta</Badge>{/if}
        {#if item.stage === 'alpha'}<Badge variant="destructive" class="shrink-0">Alpha</Badge>{/if}
      </div>
      <p class="flex min-w-0 items-center gap-1 text-xs font-medium" style="color: var(--tone)">
        <span class="truncate">{t(STORE_KINDS[item.kind].labelKey)}{item.extends ? ` · ${item.extends}` : ''}</span>
        {#if item.bundled}
          <span class="truncate text-muted-foreground">· {originLabel(item)}</span>
        {:else if item.origin && item.kind === 'module'}
          <Badge variant="outline" class="shrink-0 px-1.5 py-0 text-[0.65rem]" title={originLabel(item)}>{t('store.community')}</Badge>
        {/if}
      </p>
    </div>
  </div>

  <p class="pointer-events-none relative mt-3 line-clamp-2 min-h-10 text-sm text-muted-foreground">{item.summary || item.description || ' '}</p>

  {#if progress}
    <div class="pointer-events-none relative mt-4 space-y-1.5">
      <ProgressBar status={progress.status} />
      <p class="truncate text-xs text-muted-foreground" title={progress.step}>
        {#if progress.status === 'queued' && progress.stalled}{t('store.card.stalled')}
        {:else if progress.status === 'queued'}{t('store.card.waiting')}
        {:else if progress.status === 'done'}{t('store.card.done')}
        {:else if progress.status === 'failed'}{progress.step ? t('store.card.failedStep', { step: progress.step }) : t('store.card.failed')}
        {:else}{progress.step || t('store.action.busy')}{/if}
      </p>
    </div>
  {:else}
  <div class="pointer-events-none relative mt-4 flex items-center justify-between gap-2">
    <span class="font-mono text-xs text-muted-foreground">
      {#if item.state === 'update'}{item.installedVersion} → {item.version}{:else}{item.version ?? ''}{/if}
    </span>
    {#if acting}
      <button
        type="button"
        onclick={onaction}
        class="pointer-events-auto z-10 rounded-full px-3.5 py-1 text-xs font-semibold transition-colors hover:brightness-95"
        style="background: color-mix(in srgb, var(--tone) 15%, transparent); color: var(--tone)"
      >
        {actionLabel(item)}
      </button>
    {:else if item.state === 'busy'}
      <span class="flex items-center gap-1 text-xs text-muted-foreground"><LoaderCircle class="size-3.5 animate-spin" />{t('store.card.busy')}</span>
    {:else if item.state === 'blocked'}
      <span class="flex items-center gap-1 text-xs text-muted-foreground" title={item.blocker}><Lock class="size-3.5" />{t('store.card.blocked')}</span>
    {:else if item.bundled && item.state === 'installed' && canManage && ontoggle}
      <Hint text={t(item.enabled ? 'store.toggle.on' : 'store.toggle.off', { name: item.label })}>
        <span class="pointer-events-auto z-10 flex items-center">
          <Switch checked={item.enabled !== false} onCheckedChange={(on) => ontoggle(on)} aria-label={t('store.toggle.label', { name: item.label })} />
        </span>
      </Hint>
    {:else if item.state === 'installed'}
      <span class="flex items-center gap-1 text-xs text-muted-foreground"><Check class="size-3.5" />{item.enabled === false ? t('store.card.off') : t('store.card.installed')}</span>
    {:else}
      <span class="text-xs text-muted-foreground">{actionLabel(item)}</span>
    {/if}
  </div>
  {/if}
</article>
