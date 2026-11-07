<!--
  Vorlagen für Seiten (Dashboard 0.4): eigene und für die Gruppen des Kontos freigegebene, mit Suche.

  Je Vorlage: „Als Seite anlegen“ (eine Kopie gehört dem Konto), und für den Besitzer Teilen (Baustein
  des Core, `ShareDialog`), Vorgabe der Gruppen (nur mit dem Recht `dashboard.vorgabe`) und Löschen.
  „Diese Seite als Vorlage speichern“ steht oben - die Seite, die gerade offen ist.
-->
<script lang="ts">
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import ShareDialog from '#core/platform/sharing/ShareDialog.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { House, LayoutTemplate, Plus, Save, Search, Share2, Trash2 } from '@lucide/svelte';
  import type { Board } from '../lib/layout';
  import {
    createTemplate,
    deleteTemplate,
    filterTemplates,
    listTemplates,
    ownTemplate,
    pickDefault,
    templateFromBoard,
    updateTemplate,
    type BoardTemplate
  } from '../lib/templates';

  interface Props {
    open: boolean;
    /** Die offene Seite - für „als Vorlage speichern“. */
    board: Board | null;
    /** Darf die Vorgabe der Gruppen setzen (`dashboard.vorgabe`). */
    canSetDefault: boolean;
    /** Eine Vorlage, die gleich hervorgehoben wird (`/dashboard?vorlage=<id>` aus der Suche). */
    focus?: string | null;
    onuse: (template: BoardTemplate) => void;
  }

  let { open = $bindable(), board, canSetDefault, focus = null, onuse }: Props = $props();

  let templates = $state<BoardTemplate[] | null>(null);
  let query = $state('');
  let name = $state('');
  let description = $state('');
  let saving = $state(false);
  let sharing = $state<BoardTemplate | null>(null);

  const shown = $derived(filterTemplates(templates ?? [], query));
  const current = $derived(pickDefault(templates ?? []));

  async function load() {
    try {
      templates = await listTemplates();
    } catch (e) {
      templates = [];
      toast.error(t('dashboard.templates.loadFailed'), { description: e instanceof Error ? e.message : String(e) });
    }
  }

  $effect(() => {
    if (!open) return;
    templates = null;
    query = '';
    name = board?.name ?? '';
    description = '';
    void load();
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!board || !name.trim()) return;
    saving = true;
    try {
      await createTemplate(templateFromBoard(board, name, description));
      toast.success(t('dashboard.templates.saved', { name: name.trim() }));
      await load();
    } catch (e) {
      toast.error(t('dashboard.templates.saveFailed'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      saving = false;
    }
  }

  async function toggleDefault(template: BoardTemplate) {
    try {
      await updateTemplate(template.id, { default_since: template.default_since ? null : new Date().toISOString() });
      toast.success(t(template.default_since ? 'dashboard.templates.defaultOff' : 'dashboard.templates.defaultOn', { name: template.name }));
      await load();
    } catch (e) {
      toast.error(t('dashboard.templates.saveFailed'), { description: e instanceof Error ? e.message : String(e) });
    }
  }

  async function remove(template: BoardTemplate) {
    const ok = await confirmAction({
      title: t('dashboard.templates.deleteTitle', { name: template.name }),
      description: t('dashboard.templates.deleteText'),
      confirmLabel: t('dashboard.home.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteTemplate(template.id);
      toast.success(t('dashboard.templates.deleted', { name: template.name }));
      await load();
    } catch (e) {
      toast.error(t('dashboard.templates.saveFailed'), { description: e instanceof Error ? e.message : String(e) });
    }
  }
</script>

<Dialog.Root bind:open>
  <Dialog.Content class="max-h-[85vh] overflow-y-auto sm:max-w-lg">
    <Dialog.Header>
      <Dialog.Title>{t('dashboard.templates.title')}</Dialog.Title>
      <Dialog.Description class="sr-only">{t('dashboard.templates.description')}</Dialog.Description>
    </Dialog.Header>

    <div class="min-w-0 space-y-4">
      {#if board}
        <form class="space-y-3 rounded-md border bg-muted/40 p-3" onsubmit={save}>
          <div class="space-y-1.5">
            <Label for="template-name">{t('dashboard.templates.name')}</Label>
            <Input id="template-name" bind:value={name} maxlength={80} required />
          </div>
          <div class="space-y-1.5">
            <Label for="template-description">{t('dashboard.templates.descriptionField')}</Label>
            <Input id="template-description" bind:value={description} maxlength={200} />
          </div>
          <Button type="submit" size="sm" variant="outline" disabled={saving || !name.trim()}>
            <Save /> {t('dashboard.templates.saveCurrent')}
          </Button>
        </form>
      {/if}

      <div class="relative">
        <Search class="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          type="search"
          class="pl-8"
          placeholder={t('dashboard.templates.search')}
          aria-label={t('dashboard.templates.search')}
          bind:value={query}
        />
      </div>

      {#if templates === null}
        <div class="space-y-2"><Skeleton class="h-14 w-full" /><Skeleton class="h-14 w-full" /></div>
      {:else if shown.length === 0}
        <div class="flex flex-col items-center gap-2 rounded-md border border-dashed bg-card p-6 text-center text-sm text-muted-foreground">
          <LayoutTemplate class="size-5" />
          <p>{t(templates.length ? 'dashboard.templates.noHits' : 'dashboard.templates.empty')}</p>
        </div>
      {:else}
        <ul class="space-y-2" aria-label={t('dashboard.templates.title')}>
          {#each shown as template (template.id)}
            {@const own = ownTemplate(template)}
            <li
              class="flex items-center gap-2 rounded-md border p-3 {focus === template.id ? 'ring-2 ring-primary/50' : ''}"
            >
              <div class="min-w-0 flex-1">
                <p class="flex items-center gap-1.5 truncate text-sm font-medium">
                  {template.name}
                  {#if current?.id === template.id}
                    <Hint text={t('dashboard.templates.isDefault')}>
                      <House class="size-3.5 shrink-0 text-primary" aria-label={t('dashboard.templates.isDefault')} />
                    </Hint>
                  {/if}
                </p>
                <p class="truncate text-xs text-muted-foreground">
                  {[
                    t('dashboard.templates.widgets', { count: template.widgets?.length ?? 0 }),
                    own ? '' : t('dashboard.templates.from', { owner: template.owner_name ?? '' }),
                    template.description
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </p>
              </div>
              <Hint text={t('dashboard.templates.use')}>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={t('dashboard.templates.useNamed', { name: template.name })}
                  onclick={() => onuse(template)}
                >
                  <Plus />
                </Button>
              </Hint>
              {#if own}
                <Hint text={t('sharing.button')}>
                  <Button variant="ghost" size="icon-sm" aria-label={t('sharing.button')} onclick={() => (sharing = template)}>
                    <Share2 />
                  </Button>
                </Hint>
                {#if canSetDefault}
                  {@const label = t(template.default_since ? 'dashboard.templates.defaultRemove' : 'dashboard.templates.defaultSet')}
                  <Hint text={label}>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={label}
                      aria-pressed={!!template.default_since}
                      onclick={() => toggleDefault(template)}
                    >
                      <House class={template.default_since ? 'text-primary' : ''} />
                    </Button>
                  </Hint>
                {/if}
                <Hint text={t('dashboard.templates.delete')}>
                  <Button variant="ghost" size="icon-sm" aria-label={t('dashboard.templates.delete')} onclick={() => remove(template)}>
                    <Trash2 />
                  </Button>
                </Hint>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  </Dialog.Content>
</Dialog.Root>

{#if sharing}
  <ShareDialog table="dashboard_templates" id={sharing.id} name={sharing.name} onClose={() => (sharing = null)} onSaved={() => load()} />
{/if}
