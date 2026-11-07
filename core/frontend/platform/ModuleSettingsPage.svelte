<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { onMount } from 'svelte';
  import { beforeNavigate } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { loadSettings, saveSettings } from '#core/api/account.ts';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ModuleValues } from '#core/platform/settingsDraft.ts';
  import { Check, LoaderCircle, RotateCcw } from '@lucide/svelte';

  /**
   * Die Einstellungen **eines** Moduls, auf einer Seite des Moduls.
   *
   * Vorher stand jedes Modul als Bereich in den Einstellungen der Plattform
   * („Üben"). Dort gehört nur hin, was allen gehört - Darstellung, Geräte,
   * Konto. Was ein Modul einstellt, findet man jetzt im Modul selbst; das Modul
   * legt dafür eine Route an und zeichnet nur diese Komponente hinein.
   *
   * Der Mechanismus bleibt der des Moduls: dieselbe Beschreibung der Felder
   * (`spec`), dieselbe Komponente, dieselben vier Rückrufe. Gespeichert werden
   * nur die Werte dieses Moduls - `/api/settings` schreibt Module einzeln.
   */
  interface Props {
    /** Die Kennung aus `module.json`, z. B. `scripts`. */
    moduleId: string;
  }

  let { moduleId }: Props = $props();

  let contribution = $derived(modules.all.find((entry) => entry.id === moduleId)?.settings ?? null);

  let saved = $state<ModuleValues | null>(null);
  let draft = $state<ModuleValues | null>(null);
  let phase = $state<'idle' | 'saving' | 'saved' | 'error'>('idle');
  /** Schlüssel des Ladefehlers - übersetzt erst beim Zeichnen. */
  let error = $state('');

  const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
  const copy = <T,>(value: T): T => JSON.parse(JSON.stringify(value));

  function sectionDirty(section: string): boolean {
    if (!contribution || !saved || !draft) return false;
    return (contribution.spec.sections[section] ?? []).some((key) => !same(saved![key], draft![key]));
  }

  let dirtySections = $derived(
    contribution && saved && draft
      ? Object.keys(contribution.spec.sections).filter((section) => sectionDirty(section))
      : []
  );
  let dirty = $derived(!!saved && !!draft && !same(saved, draft));

  onMount(async () => {
    if (!(await requireUser()) || !contribution) return;
    try {
      const payload = await loadSettings();
      const values = contribution.spec.fromApi(
        (payload?.modules as Record<string, Record<string, unknown>> | undefined)?.[moduleId] ?? {}
      );
      saved = copy(values);
      draft = copy(values);
    } catch {
      error = 'modules.settings.loadFailed';
    }
  });

  function set(key: string, value: unknown) {
    if (!draft) return;
    draft = { ...draft, [key]: value };
    if (phase !== 'saving') phase = 'idle';
  }

  function discard(section?: string) {
    if (!contribution || !saved || !draft) return;
    if (!section) {
      draft = copy(saved);
    } else {
      const next = { ...draft };
      for (const key of contribution.spec.sections[section] ?? []) next[key] = copy(saved[key]);
      draft = next;
    }
    phase = 'idle';
  }

  async function save() {
    if (!draft) return;
    phase = 'saving';
    error = '';
    const sent = copy(draft);
    const result = await saveSettings({ modules: { [moduleId]: sent } });
    if (!result.ok) {
      phase = 'error';
      toast.error(t('modules.notSaved'), { description: result.message });
      return;
    }
    saved = sent;
    phase = 'saved';
    setTimeout(() => {
      if (phase === 'saved') phase = 'idle';
    }, 2500);
  }

  // Ungesichertes nicht still verlieren - wie auf der Einstellungsseite der Plattform.
  beforeNavigate(async (navigation) => {
    if (!dirty || navigation.type === 'leave') return;
    navigation.cancel();
    const leave = await confirmAction({
      title: t('modules.settings.leave.title'),
      description: t('modules.settings.leave.text'),
      confirmLabel: t('common.discard'),
      destructive: true
    });
    if (leave && navigation.to) {
      discard();
      window.location.assign(navigation.to.url.href);
    }
  });
</script>

{#if !contribution}
  <p class="text-sm text-muted-foreground">{t('modules.settings.none')}</p>
{:else}
  <!-- Kopf wie in den Einstellungen der Plattform (`SettingsPage`): oben auf der Seite, ohne
       eigene Fläche, `py-4`, darunter 24 px bis zum ersten Abschnitt. -->
  <div class="space-y-6">
    <div
      class="-mt-4 flex flex-wrap items-center justify-between gap-4 py-4"
    >
      <h2 class="text-2xl font-bold tracking-tight">{t('modules.settings.title')}</h2>
      <div class="flex items-center gap-2">
        {#if dirty}
          <Button size="sm" variant="ghost" onclick={() => discard()}>
            <RotateCcw size={16} class="mr-1.5" />{t('modules.settings.discardAll')}
          </Button>
        {/if}
        <Button size="sm" disabled={!dirty || phase === 'saving'} onclick={save}>
          {#if phase === 'saving'}
            <LoaderCircle size={16} class="mr-1.5 animate-spin" />{t('modules.settings.saving')}
          {:else if phase === 'saved' && !dirty}
            <Check size={16} class="mr-1.5" />{t('modules.settings.saved')}
          {:else}
            {t('common.save')}
            {#if dirtySections.length > 0}<Badge variant="secondary" class="ml-2">{dirtySections.length}</Badge>{/if}
          {/if}
        </Button>
      </div>
    </div>

    {#if error}
      <Alert variant="destructive"><AlertDescription>{t(error)}</AlertDescription></Alert>
    {/if}

    {#if !draft}
      <div class="space-y-4"><Skeleton class="h-6 w-40" /><Skeleton class="h-24 w-full" /></div>
    {:else}
      <contribution.component values={draft} {set} isDirty={sectionDirty} discard={(section) => discard(section)} />
    {/if}
  </div>
{/if}
