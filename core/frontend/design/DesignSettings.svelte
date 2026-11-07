<script lang="ts">
  import { tick } from 'svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import CssEditor from '#core/design/CssEditor.svelte';
  import { Slider } from '#core/design/ui/slider/index.ts';
  import { ColorField } from '#core/design/ui/color-field/index.ts';
  import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '#core/design/ui/collapsible/index.ts';
  import { Separator } from '#core/design/ui/separator/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { ChevronDown, Code2, Download, RotateCcw, Users } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { currentUser } from '#core/auth/auth.ts';
  import { saveTeamTheme } from '#core/api/brand.ts';
  import { applyBrand, brand } from '#core/design/brand/brandState.svelte.ts';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    clearColor,
    emptyTheme,
    FONTS,
    hasChanges,
    MEANING_COLORS,
    NEUTRAL_COLORS,
    PRESETS,
    readToken,
    setColor,
    SHAPES,
    themeToStylesheet,
    type ColorSpec,
    type DesignTheme,
    type ShapeSpec
  } from '#core/design/designTheme.svelte.ts';
  import type { Mode } from '#core/platform/types.ts';
  import type { Oklch } from '#core/design/color.ts';

  /**
   * Das Design ändern, ohne den Quelltext anzufassen.
   *
   * Jede Änderung wirkt sofort auf die ganze Seite - das ist der Punkt: man
   * sieht die Farbe an den Karten, Knöpfen und Abzeichen ringsum, während man
   * sie wählt, statt sie sich vorzustellen.
   *
   * Gesteuert von aussen: diese Komponente hält keinen Zustand und sichert
   * nichts. Vorher hatte sie einen eigenen „Für alle Geräte sichern"-Knopf, und
   * damit hatte die Einstellungsseite drei verschiedene Speicher-Muster
   * gleichzeitig. Jetzt gibt es eines, und es gehört der Seite.
   */
  interface Props {
    theme: DesignTheme;
    /** Welche Helligkeit bearbeitet wird - immer die, die man gerade sieht. */
    mode: Mode;
    /** Trägt der Abschnitt etwas Ungespeichertes? */
    dirty?: boolean;
    onchange: (next: DesignTheme) => void;
    ondiscard?: () => void;
  }

  let { theme, mode, dirty = false, onchange, ondiscard }: Props = $props();

  /** Hochgezählt bei jeder Änderung, damit die Farbfelder neu ablesen, was
   *  nach dem Einspielen tatsächlich gilt. */
  let revision = $state(0);
  let editorOpen = $state(false);
  let cssDraft = $state('');

  let changed = $derived(hasChanges(theme));

  /** Was die Seite in diesem Moment zeigt - eigener Wert oder Vorgabe. */
  function colorNow(spec: ColorSpec): Oklch | null {
    void revision;
    return readToken(spec.token);
  }

  function isOverridden(spec: ColorSpec): boolean {
    return Object.keys(theme[mode]).some(
      (key) => key === spec.token || key.startsWith(`${spec.token}-`)
    );
  }

  async function commit(next: DesignTheme) {
    onchange(next);
    // Erst nach dem Zeichnen ablesen, sonst zeigen die Felder noch den Wert
    // von vorhin.
    await tick();
    revision += 1;
  }

  function shapeValue(spec: ShapeSpec): number {
    const raw = theme.base[spec.token];
    if (!raw) return spec.fallback;
    const parsed = Number.parseFloat(raw);
    return Number.isFinite(parsed) ? parsed : spec.fallback;
  }

  function setShape(spec: ShapeSpec, value: number) {
    void commit({
      ...theme,
      base: { ...theme.base, [spec.token]: `${value}${spec.unit}` }
    });
  }

  let activeFont = $derived(
    FONTS.find((font) => font.stack === theme.base['font-sans'])?.id ?? 'system'
  );

  function setFont(id: string) {
    const base = { ...theme.base };
    const font = FONTS.find((option) => option.id === id);
    if (!font || id === 'system') delete base['font-sans'];
    else base['font-sans'] = font.stack;
    void commit({ ...theme, base });
  }

  function applyPreset(id: string) {
    const preset = PRESETS.find((entry) => entry.id === id);
    if (!preset) return;
    // Das freie CSS gehört nicht zur Vorgabe und bleibt stehen.
    void commit({ ...structuredClone(preset.theme), css: theme.css });
  }

  /** Admins: dieses Design als Vorgabe für alle (Einstellungen → Darstellung). */
  async function shareTheme(share: boolean) {
    try {
      applyBrand(await saveTeamTheme(share ? theme : null));
      toast.success(share ? t('design.team.saved') : t('design.team.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function resetAll() {
    const confirmed = await confirmAction({
      title: t('design.reset.title'),
      description: t('design.reset.description'),
      confirmLabel: t('design.reset.confirm'),
      destructive: true
    });
    if (!confirmed) return;
    cssDraft = '';
    await commit(emptyTheme());
  }

  function applyCss() {
    void commit({ ...theme, css: cssDraft });
  }

  function exportStylesheet() {
    const blob = new Blob([themeToStylesheet(theme)], { type: 'text/css;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    // Benannt nach dem Produkt (`websuite-design.css`), nicht nach dem Core.
    link.download = `${BRAND.name.toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'design'}-design.css`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  }

  /** Der Hinweis zum Notausgang - geteilt um `{code}`, das als `<code>` dasteht. */
  let cssNote = $derived(t('design.css.note').split('{code}'));

  // Der Entwurf folgt dem Design, solange niemand im Feld tippt.
  $effect(() => {
    if (!editorOpen) cssDraft = theme.css;
  });
</script>

<SettingsSection
  title={t('design.title')}
  description={t('design.description')}
  {dirty}
  {ondiscard}
>
  <div class="space-y-4">
    <div class="space-y-2">
      <Label>{t('design.preset')}</Label>
      <!-- Raster statt Umbruch: sonst steht die vierte Vorlage allein in einer Zeile. -->
      <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {#each PRESETS as preset (preset.id)}
          <button
            type="button"
            class="rounded-md border border-input px-3 py-2 text-left transition-colors hover:bg-accent"
            onclick={() => applyPreset(preset.id)}
          >
            <span class="block text-sm font-medium">{t(preset.labelKey)}</span>
            <span class="block text-xs text-muted-foreground">{t(preset.hintKey)}</span>
          </button>
        {/each}
      </div>
    </div>

    <!--
      Aufklappbar, weil der Editor sonst die vier anderen Reiter überdeckt: nur
      die Farben sind über dreissig Felder. Zugeklappt ist der Normalfall - wer
      eine Vorgabe wählt, braucht sie gar nicht.
    -->
    <Collapsible>
      {#snippet children()}
        <CollapsibleTrigger>
          {#snippet child({ props })}
            <button
              {...props}
              class="group flex w-full items-baseline justify-between gap-2 text-left"
            >
              <span class="text-sm font-medium">{t('design.colors')}</span>
              <span class="flex items-center gap-2 text-xs text-muted-foreground">
                <!-- Gesagt statt erraten: die beiden Helligkeiten haben eigene
                     Werte, und man bearbeitet immer die, die man gerade sieht.
                     Umgeschaltet wird in diesem Reiter, ein Stück weiter oben. -->
                {mode === 'dark' ? t('design.colors.modeDark') : t('design.colors.modeLight')}
                <ChevronDown
                  size={16}
                  class="transition-transform group-data-[state=open]:rotate-180"
                />
              </span>
            </button>
          {/snippet}
        </CollapsibleTrigger>
        <CollapsibleContent>
          {#snippet children()}
            <div class="grid gap-x-6 gap-y-3 pt-3 sm:grid-cols-2">
              {#each NEUTRAL_COLORS as spec (spec.token)}
                {#key revision}
                  <ColorField
                    label={t(spec.labelKey)}
                    hint={spec.hintKey ? t(spec.hintKey) : undefined}
                    value={colorNow(spec)}
                    overridden={isOverridden(spec)}
                    onchange={(value) => commit(setColor(theme, spec, mode, value))}
                    onreset={() => commit(clearColor(theme, spec, mode))}
                  />
                {/key}
              {/each}
            </div>
          {/snippet}
        </CollapsibleContent>
      {/snippet}
    </Collapsible>

    <Collapsible>
      {#snippet children()}
        <CollapsibleTrigger>
          {#snippet child({ props })}
            <button
              {...props}
              class="group flex w-full items-baseline justify-between gap-2 text-left"
            >
              <span class="text-sm font-medium">{t('design.meanings')}</span>
              <ChevronDown
                size={16}
                class="text-muted-foreground transition-transform group-data-[state=open]:rotate-180"
              />
            </button>
          {/snippet}
        </CollapsibleTrigger>
        <CollapsibleContent>
          {#snippet children()}
            <div class="space-y-3 pt-3">
              <div class="grid gap-x-6 gap-y-3 sm:grid-cols-2">
                {#each MEANING_COLORS as spec (spec.token)}
                  {#key revision}
                    <ColorField
                      label={t(spec.labelKey)}
                      hint={spec.hintKey ? t(spec.hintKey) : undefined}
                      value={colorNow(spec)}
                      overridden={isOverridden(spec)}
                      onchange={(value) => commit(setColor(theme, spec, mode, value))}
                      onreset={() => commit(clearColor(theme, spec, mode))}
                    />
                  {/key}
                {/each}
              </div>
            </div>
          {/snippet}
        </CollapsibleContent>
      {/snippet}
    </Collapsible>

    <div class="space-y-4">
      <Label>{t('design.shapeAndFont')}</Label>
      {#each SHAPES as spec (spec.token)}
        <div class="space-y-1">
          <div class="flex items-baseline justify-between gap-2">
            <label class="text-sm" for={`shape-${spec.token}`}>
              {t(spec.labelKey)}
              <span class="text-xs text-muted-foreground">· {t(spec.hintKey)}</span>
            </label>
            <span class="tabular-nums text-xs text-muted-foreground">
              {shapeValue(spec)}{spec.unit}
            </span>
          </div>
          <!-- `type="single"` ist bei bits-ui Pflicht; ohne das erwartet der
               Regler eine Liste von Werten und mehrere Griffe. -->
          <Slider
            type="single"
            id={`shape-${spec.token}`}
            label={t(spec.labelKey)}
            min={spec.min}
            max={spec.max}
            step={spec.step}
            value={shapeValue(spec)}
            onValueChange={(value) => setShape(spec, value)}
          />
        </div>
      {/each}

      <div class="space-y-2">
        <Label>{t('design.font')}</Label>
        <div class="relative flex flex-wrap gap-2">
          <SelectionPill />
          {#each FONTS as font (font.id)}
            <button
              type="button"
              style={`font-family: ${font.stack}`}
              class="relative rounded-full px-3 py-1.5 text-sm transition-colors {activeFont ===
              font.id
                ? 'font-medium text-foreground'
                : 'text-muted-foreground hover:text-foreground'}"
              aria-pressed={activeFont === font.id}
              onclick={() => setFont(font.id)}
            >
              {t(font.labelKey)}
            </button>
          {/each}
        </div>
      </div>
    </div>

    <Separator />

    <!-- Eigenes CSS und die zwei Knöpfe für das ganze Design in einer Zeile. -->
    <Collapsible bind:open={editorOpen}>
      {#snippet children()}
        <div class="flex flex-wrap items-center gap-2">
          <CollapsibleTrigger>
            {#snippet child({ props })}
              <button {...props} class="flex items-center gap-2 text-sm font-medium hover:underline">
                <Code2 size={16} />
                {t('design.css.title')}
              </button>
            {/snippet}
          </CollapsibleTrigger>
          <div class="flex-1"></div>
          <Button variant="outline" size="sm" onclick={exportStylesheet} disabled={!changed}>
            <Download size={15} class="mr-1.5" />{t('design.css.export')}
          </Button>
          <Button variant="ghost" size="sm" onclick={resetAll} disabled={!changed}>
            <RotateCcw size={15} class="mr-1.5" />{t('design.resetAll')}
          </Button>
        </div>
        {#if $currentUser?.is_staff}
          <!-- Admins: das eigene Design als Vorgabe für alle - wie Logo und Hintergrund. -->
          <div class="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onclick={() => shareTheme(true)}>
              <Users size={15} class="mr-1.5" />{t('design.team.share')}
            </Button>
            {#if brand.overrides.theme}
              <Button variant="ghost" size="sm" onclick={() => shareTheme(false)}>{t('design.team.remove')}</Button>
            {/if}
          </div>
        {/if}
        <CollapsibleContent>
          {#snippet children()}
            <div class="space-y-2 pt-3">
              <p class="text-xs text-muted-foreground">
                {cssNote[0]}<code>?design=aus</code>{cssNote[1] ?? ''}
              </p>
              <CssEditor value={cssDraft} onchange={(next) => (cssDraft = next)} />
              <div class="flex gap-2">
                <Button size="sm" onclick={applyCss}>{t('design.css.apply')}</Button>
                <Button size="sm" variant="ghost" onclick={() => (cssDraft = theme.css)}>
                  {t('common.discard')}
                </Button>
              </div>
            </div>
          {/snippet}
        </CollapsibleContent>
      {/snippet}
    </Collapsible>
  </div>
</SettingsSection>
