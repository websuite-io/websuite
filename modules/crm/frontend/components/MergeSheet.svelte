<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { fieldValue, mergeOrganizations, previewMerge, type MergePreview } from '../lib/cleanData';
  import { statusLabelKey } from '../lib/status';
  import { personName } from '../lib/chronicle';
  import type { TeamMember } from '../types';

  /**
   * Zwei (oder mehr) Organisationen zusammenführen (CRM 0.8): welche bleibt, je Feld welcher Wert,
   * und was mitzieht - Kontakte, Chronik, Leads und die Zeilen anderer Module. Erst die Vorschau
   * (`/api/crm/merge/preview`), dann bestätigt; rückgängig gibt es nicht.
   */
  let {
    open = $bindable(),
    ids,
    team = new Map(),
    onmerged
  }: {
    open: boolean;
    /** Die Beteiligten - die erste bleibt, solange niemand eine andere wählt. */
    ids: string[];
    team?: Map<number, TeamMember>;
    onmerged?: (targetId: string) => void;
  } = $props();

  let targetId = $state('');
  let preview = $state<MergePreview | null>(null);
  let choices = $state<Record<string, string>>({});
  let loading = $state(false);
  let merging = $state(false);
  let error = $state('');
  /** Eigene Bestätigungen: was verloren geht, was Kunden im Portal danach sehen. */
  let confirmLoss = $state(false);
  let confirmPortal = $state(false);

  $effect(() => {
    if (open && ids.length >= 2) {
      targetId = ids[0];
      void load();
    }
  });

  async function load() {
    loading = true;
    error = '';
    confirmLoss = false;
    confirmPortal = false;
    try {
      preview = await previewMerge(targetId, ids.filter((id) => id !== targetId));
      choices = Object.fromEntries(preview.fields.map((f) => [f.field, f.choice]));
    } catch (e) {
      preview = null;
      error = (e as Error).message;
    } finally {
      loading = false;
    }
  }

  function chooseTarget(id: string) {
    if (id === targetId) return;
    targetId = id;
    void load();
  }

  let everyone = $derived(preview ? [preview.target, ...preview.sources] : []);
  let ready = $derived(
    !!preview &&
      !preview.blocked.length &&
      (!preview.dropped.length || confirmLoss) &&
      (!preview.portal.length || confirmPortal)
  );
  const nameOf = (id: string) => everyone.find((o) => o.id === id)?.name ?? '';

  const FIELD_LABELS: Record<string, string> = {
    name: 'crm.field.name', kind: 'crm.field.kind', industry: 'crm.field.industry', street: 'crm.field.street',
    postal_code: 'crm.field.postalCode', city: 'crm.field.city', country: 'crm.field.country',
    website: 'crm.field.website', email: 'crm.field.email', phone: 'crm.field.phone', notes: 'crm.field.notes',
    status: 'crm.field.status', source: 'crm.field.source', assigned_to_id: 'crm.field.assignedTo',
    contact_id: 'crm.field.contactPerson'
  };

  function shown(field: string, value: unknown): string {
    if (field === 'status' && typeof value === 'string') return t(statusLabelKey(value));
    if (field === 'assigned_to_id') return value ? personName(team.get(Number(value)), t) : '–';
    return fieldValue(value);
  }

  async function submit() {
    if (!preview) return;
    const sources = preview.sources.map((s) => s.id);
    const ok = await confirmAction({
      title: t('crm.merge.confirm.title', { count: sources.length + 1 }),
      description: t('crm.merge.confirm.description', { name: preview.target.name, count: sources.length }),
      confirmLabel: t('crm.merge.do'),
      destructive: true
    });
    if (!ok) return;
    merging = true;
    try {
      const result = await mergeOrganizations(targetId, sources, choices, { loss: confirmLoss, portal: confirmPortal });
      toast.success(t('crm.merge.done', { name: nameOf(targetId) }));
      open = false;
      onmerged?.(result.target);
    } catch (e) {
      toast.error(t('crm.merge.failed'), { description: (e as Error).message });
    } finally {
      merging = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <!-- Ohne Fokus auf das „i“ beim Öffnen - sonst steht der Tooltip über der Auswahl. -->
  <Sheet.Content side="right" class="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-2xl" onOpenAutoFocus={(e) => e.preventDefault()}>
    <Sheet.Header>
      <Sheet.Title class="flex items-center gap-1">{t('crm.merge.title')}<InfoHint text={t('crm.merge.hint')} /></Sheet.Title>
    </Sheet.Header>
    <div class="space-y-8 px-4 pb-6">
      {#if loading && !preview}
        <Skeleton class="h-40 w-full" />
      {:else if error}
        <p class="text-sm text-destructive">{error}</p>
      {:else if preview}
        <section class="space-y-4">
          <h3 class="text-sm font-medium">{t('crm.merge.keeps')}</h3>
          <div class="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label={t('crm.merge.keeps')}>
            {#each everyone as org (org.id)}
              <label class="flex min-w-0 cursor-pointer items-start gap-2 rounded-md border p-3 text-sm {org.id === targetId ? 'border-primary bg-primary/5' : 'bg-muted/40'}">
                <input type="radio" name="merge-target" class="mt-1 accent-primary" checked={org.id === targetId} onchange={() => chooseTarget(org.id)} />
                <span class="min-w-0">
                  <span class="block truncate font-medium">{org.name}</span>
                  <span class="block text-xs text-muted-foreground">{[formatNumber(org.display_id), org.city, t(statusLabelKey(org.status))].filter(Boolean).join(' · ')}</span>
                </span>
              </label>
            {/each}
          </div>
        </section>

        {#if preview.fields.length}
          <section class="space-y-4">
            <h3 class="text-sm font-medium">{t('crm.merge.fields')}</h3>
            <div class="space-y-4">
              {#each preview.fields as row (row.field)}
                <fieldset class="space-y-1.5">
                  <legend class="text-sm text-muted-foreground">{row.custom ? row.label : t(FIELD_LABELS[row.field] ?? row.field)}</legend>
                  <div class="grid gap-2 sm:grid-cols-2">
                    {#each row.options as option (option.organization_id)}
                      <label class="flex min-w-0 cursor-pointer items-start gap-2 rounded-md border bg-muted/40 p-3 text-sm">
                        <input type="radio" name="merge-{row.field}" class="mt-1 accent-primary" value={option.organization_id} bind:group={choices[row.field]} />
                        <span class="min-w-0 whitespace-pre-line break-words {row.field === 'notes' ? 'line-clamp-4' : ''}">{shown(row.field, option.value)}</span>
                      </label>
                    {/each}
                    {#if row.field === 'notes'}
                      <label class="flex cursor-pointer items-start gap-2 rounded-md border bg-muted/40 p-3 text-sm">
                        <input type="radio" name="merge-notes" class="mt-1 accent-primary" value="both" bind:group={choices.notes} />
                        <span>{t('crm.merge.notesBoth')}</span>
                      </label>
                    {/if}
                  </div>
                </fieldset>
              {/each}
            </div>
          </section>
        {/if}

        <section class="space-y-4">
          <h3 class="text-sm font-medium">{t('crm.merge.moving')}</h3>
          <ul class="space-y-1 text-sm">
            <li>{t('crm.merge.moving.contacts', { count: preview.moving.contacts })}</li>
            <li>{t('crm.merge.moving.activities', { count: preview.moving.activities })}</li>
            {#each preview.others as other (other.kind)}
              <li>{other.label}: {other.count}</li>
            {/each}
          </ul>
          {#if preview.blocked.length}
            <div class="rounded-md border border-destructive/40 bg-muted/40 p-3 text-sm" role="alert">
              <p class="font-medium text-destructive">{t('crm.merge.blocked')}</p>
              <ul class="mt-1 text-muted-foreground">
                {#each preview.blocked as entry (entry.kind)}<li>{entry.label}</li>{/each}
              </ul>
            </div>
          {/if}
          {#if preview.dropped.length}
            <div class="space-y-1.5 rounded-md border bg-muted/40 p-3 text-sm">
              <p class="font-medium">{t('crm.merge.dropped')}</p>
              <ul class="text-muted-foreground">
                {#each preview.dropped as entry (entry.kind)}<li>{entry.label}: {entry.count}</li>{/each}
              </ul>
              <label class="flex cursor-pointer items-start gap-2">
                <input type="checkbox" class="mt-1 accent-primary" bind:checked={confirmLoss} />
                <span>{t('crm.merge.confirmLoss')}</span>
              </label>
            </div>
          {/if}
          {#if preview.portal.length}
            <div class="space-y-1.5 rounded-md border border-destructive/40 bg-muted/40 p-3 text-sm">
              <p class="font-medium">{t('crm.merge.portal', { count: preview.portal.reduce((n, e) => n + e.count, 0) })}</p>
              <label class="flex cursor-pointer items-start gap-2">
                <input type="checkbox" class="mt-1 accent-primary" bind:checked={confirmPortal} />
                <span>{t('crm.merge.confirmPortal')}</span>
              </label>
            </div>
          {/if}
          {#if preview.fresh_login}<p class="text-xs text-muted-foreground">{t('crm.merge.freshLogin')}</p>{/if}
        </section>

        <div class="flex gap-2">
          <Button variant="destructive" disabled={merging || loading || !ready} onclick={submit}>{t('crm.merge.do')}</Button>
          <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
        </div>
      {/if}
    </div>
  </Sheet.Content>
</Sheet.Root>
