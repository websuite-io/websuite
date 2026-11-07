<script lang="ts">
  import InfoHint from '#core/design/InfoHint.svelte';
  import { toast } from 'svelte-sonner';
  import { RotateCcw, Upload } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { resetBrand, saveBrandOptions, uploadBrand, type BrandOptions, type BrandSlot } from '#core/api/brand.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { applyBrand, brand, refreshBrand } from '#core/design/brand/brandState.svelte.ts';
  import SettingsSection from './SettingsSection.svelte';

  /**
   * Logo und Hintergrundbilder ändern - nur Admins, gilt für alle und wirkt sofort. Ohne
   * eigenes Logo gilt das des Produkts (`products/<produkt>/brand/`), ohne Hintergrund keiner.
   */
  void refreshBrand();

  type Entry = { slot: BrandSlot; labelKey: string; kind: 'light' | 'dark' | 'icon' | 'photo' };
  const LOGOS: Entry[] = [
    { slot: 'logo_light', labelKey: 'settings.brand.logoLight', kind: 'light' },
    { slot: 'logo_dark', labelKey: 'settings.brand.logoDark', kind: 'dark' },
    { slot: 'icon', labelKey: 'settings.brand.icon', kind: 'icon' }
  ];
  const BACKGROUNDS: Entry[] = [
    { slot: 'login_background', labelKey: 'settings.brand.loginBackground', kind: 'photo' },
    { slot: 'login_background_dark', labelKey: 'settings.brand.loginBackgroundDark', kind: 'photo' },
    { slot: 'dashboard_background', labelKey: 'settings.brand.dashboardBackground', kind: 'photo' },
    { slot: 'dashboard_background_dark', labelKey: 'settings.brand.dashboardBackgroundDark', kind: 'photo' }
  ];
  let busy = $state('');

  function preview(slot: BrandSlot): string | null {
    switch (slot) {
      case 'logo_light': return brand.logoLight;
      case 'logo_dark': return brand.logoDark;
      case 'icon': return brand.icon;
      // Die eigenen Bilder, nicht der Rückfall auf das andere - sonst sähe ein leerer Platz belegt aus.
      case 'login_background': return brand.overrides.login_background;
      case 'login_background_dark': return brand.overrides.login_background_dark;
      case 'dashboard_background': return brand.overrides.dashboard_background;
      case 'dashboard_background_dark': return brand.overrides.dashboard_background_dark;
    }
  }

  async function upload(slot: BrandSlot, input: HTMLInputElement) {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    busy = slot;
    try {
      applyBrand(await uploadBrand(slot, file));
      toast.success(t('settings.brand.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  async function setOption(key: keyof BrandOptions, value: boolean) {
    try {
      applyBrand(await saveBrandOptions({ [key]: value }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function reset(slot: BrandSlot) {
    busy = slot;
    try {
      applyBrand(await resetBrand(slot));
      toast.success(t('settings.brand.reset'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }
</script>

{#snippet slotEditor(entry: Entry)}
  {@const src = preview(entry.slot)}
  <div class="space-y-1.5">
    <p class="text-sm font-medium">{t(entry.labelKey)}</p>
    <!-- Die Vorschau auf dem Grund, auf dem das Bild erscheint: das dunkle Logo im
         dunklen Design (Klasse `dark` nur hier), Hintergründe als Ausschnitt. -->
    <div class={entry.kind === 'dark' ? 'dark' : ''}>
      {#if entry.kind === 'photo'}
        {#if src}
          <div class="h-28 rounded-md border bg-cover bg-center" style="background-image: url('{src}')"></div>
        {:else}
          <div class="flex h-28 items-center justify-center rounded-md border border-dashed bg-card text-xs text-muted-foreground">
            {t('settings.brand.noBackground')}
          </div>
        {/if}
      {:else}
        <!-- Das helle Logo und das Zeichen auf Weiss, das dunkle auf dem dunklen Grund (`.dark` oben) -
             so erkennt man jedes, egal in welchem Modus man gerade ist. -->
        <div class="flex h-20 items-center justify-center rounded-md border p-3 {entry.kind === 'dark' ? 'bg-background' : 'bg-surface-light'}">
          <img src={src} alt="" class={entry.kind === 'icon' ? 'size-10' : 'max-h-8 max-w-full'} />
        </div>
      {/if}
    </div>
    <div class="flex gap-2">
      <label class="inline-flex">
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          class="sr-only"
          disabled={busy === entry.slot}
          onchange={(e) => upload(entry.slot, e.currentTarget)}
        />
        <span class="inline-flex h-8 cursor-pointer items-center gap-1 rounded-md border px-3 text-sm transition-colors hover:bg-muted">
          <Upload size={14} />{t('settings.brand.upload')}
        </span>
      </label>
      {#if brand.overrides[entry.slot]}
        <Hint text={entry.kind === 'photo' ? t('settings.brand.removeHint') : t('settings.brand.resetHint')}>
          <Button
            variant="ghost"
            size="icon"
            class="size-8"
            disabled={busy === entry.slot}
            onclick={() => reset(entry.slot)}
            aria-label={entry.kind === 'photo' ? t('settings.brand.removeHint') : t('settings.brand.resetHint')}
          >
            <RotateCcw size={14} />
          </Button>
        </Hint>
      {/if}
    </div>
  </div>
{/snippet}

<!--
  Logo und Hintergrund in einem Abschnitt (20.10.2026) - zwei Gruppen mit Namen, die Erklärung
  steht im Tooltip am Namen.
-->
<SettingsSection title={t('settings.brand.section')}>
  <div class="space-y-6">
    <div class="space-y-3">
      <h3 class="flex items-center gap-1 text-sm font-medium">{t('settings.brand.title')}<InfoHint text={t('settings.brand.description')} /></h3>
      <div class="grid gap-4 sm:grid-cols-3">
        {#each LOGOS as entry (entry.slot)}{@render slotEditor(entry)}{/each}
      </div>
    </div>

    <div class="space-y-3">
      <h3 class="flex items-center gap-1 text-sm font-medium">{t('settings.brand.backgrounds')}<InfoHint text={t('settings.brand.backgroundsHint')} /></h3>
      <div class="grid gap-4 sm:grid-cols-2">
        {#each BACKGROUNDS as entry (entry.slot)}{@render slotEditor(entry)}{/each}
      </div>
      <label class="flex items-center gap-2 text-sm">
        <Switch
          checked={brand.overrides.options.background_everywhere}
          disabled={!brand.dashboardBackground}
          onCheckedChange={(v) => setOption('background_everywhere', v)}
        />
        {t('settings.brand.everywhere')}
      </label>
      <label class="flex items-center gap-2 text-sm">
        <Switch checked={brand.overrides.options.translucent} onCheckedChange={(v) => setOption('translucent', v)} />
        {t('settings.brand.translucent')}
      </label>
    </div>
  </div>
</SettingsSection>
