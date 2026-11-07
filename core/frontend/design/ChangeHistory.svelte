<script lang="ts">
  import { History } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadHistory, type ChangeEntry } from '#core/api/records.ts';

  /**
   * Baustein „Änderungen“ (Core 1.3.8, Verlauf je Feld) für die Detailseite einer Zeile: ein
   * Symbolknopf, dahinter ein Sheet mit jeder Änderung - wer, wann, auf welchem Weg, Feld alt → neu.
   * Der Server liefert nur, was das Konto an Zeile und Spalte sehen darf (`/api/history`).
   *
   * Das Modul gibt mit `labels` die Namen seiner Felder (sonst der Name am Modell) und mit `format`
   * die Anzeige eines Werts (Status, Priorität …) - der Core kennt keines der Felder.
   */
  interface Props {
    table: string;
    id: string;
    /** Name der Zeile für die Überschrift. */
    name: string;
    labels?: Record<string, string>;
    format?: (field: string, value: string) => string;
    /** Nach jedem Speichern hochzählen - dann lädt ein offenes Sheet neu. */
    version?: number;
  }

  let { table, id, name, labels = {}, format, version = 0 }: Props = $props();

  let open = $state(false);
  let entries = $state<ChangeEntry[] | null>(null);
  let more = $state(false);
  let failed = $state(false);
  let days = $state(730);
  let content = $state<HTMLElement | null>(null);

  /** Der Fokus geht auf das Sheet, nicht auf den Hinweis neben dem Titel - sonst verdeckt dessen Tooltip den ersten Eintrag. */
  function focusSheet(event: Event) {
    event.preventDefault();
    content?.focus();
  }

  async function load(before?: number) {
    try {
      const found = await loadHistory(table, id, before);
      entries = before ? [...(entries ?? []), ...found.entries] : found.entries;
      more = found.more;
      days = found.days;
      failed = false;
    } catch {
      failed = true;
    }
  }

  function show() {
    open = true;
    void load();
  }

  $effect(() => {
    // Neu laden, wenn sich die Zeile ändert oder gespeichert wurde, solange das Sheet offen ist.
    void version;
    void id;
    if (open) void load();
  });

  const time = (iso: string) => new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  const value = (field: string, raw: string) => (raw === '' ? t('records.history.emptyValue') : format ? format(field, raw) : raw);
  const fieldName = (entry: ChangeEntry) => labels[entry.field] ?? (entry.label || entry.field);
  const ACTIONS: Record<string, string> = {
    created: 'records.history.created',
    deleted: 'records.history.deleted',
    restored: 'records.history.restored'
  };
</script>

<Hint text={t('records.history.open')}>
  <Button variant="ghost" size="icon" aria-label={t('records.history.open')} onclick={show}><History size={16} /></Button>
</Hint>

<Sheet.Root bind:open>
  <Sheet.Content bind:ref={content} class="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-lg" onOpenAutoFocus={focusSheet}>
    <Sheet.Header>
      <div class="flex items-center gap-1.5 pr-8">
        <Sheet.Title class="truncate">{t('records.history.title', { name })}</Sheet.Title>
        <InfoHint text={t('records.history.hint', { days })} side="bottom" />
      </div>
    </Sheet.Header>
    <div class="space-y-4 px-4 pb-6">
      {#if failed}
        <p class="text-sm text-destructive">{t('records.history.loadFailed')}</p>
      {:else if entries === null}
        <Skeleton class="h-40 w-full" />
      {:else if !entries.length}
        <div class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('records.history.empty')}</div>
      {:else}
        <ol class="space-y-2">
          {#each entries as entry (entry.id)}
            <li class="space-y-1 rounded-md border bg-muted/40 p-3">
              <p class="text-xs text-muted-foreground">
                {entry.actor || t('records.history.someone')} · {time(entry.at)} · {t(`records.via.${entry.via || 'system'}`)}
              </p>
              {#if entry.action === 'changed'}
                <p class="text-sm font-medium">{fieldName(entry)}</p>
                <p class="text-sm break-words">
                  <span class="text-muted-foreground line-through decoration-muted-foreground/60">{value(entry.field, entry.old)}</span>
                  <span class="text-muted-foreground" aria-hidden="true"> → </span>
                  <span>{value(entry.field, entry.new)}</span>
                </p>
              {:else}
                <p class="text-sm">{t(ACTIONS[entry.action] ?? 'records.history.created')}</p>
              {/if}
            </li>
          {/each}
        </ol>
        {#if more}
          <Button variant="outline" size="sm" onclick={() => load(entries?.at(-1)?.id)}>{t('records.history.more')}</Button>
        {/if}
      {/if}
    </div>
  </Sheet.Content>
</Sheet.Root>
