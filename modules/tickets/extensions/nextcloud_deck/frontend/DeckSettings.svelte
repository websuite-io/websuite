<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RefreshCw } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import {
    loadBoard,
    loadDeckSettings,
    loadOrganizations,
    saveDeckSettings,
    syncNow,
    type CompanyState,
    type DeckBoard,
    type DeckSettings,
    type Status
  } from './api';

  /**
   * Nextcloud Deck einrichten (Platz `tickets.settings`): Verbindung, Board, welche Spalte welcher
   * Status ist, welches Label welche Organisation, wie oft abgeglichen wird. Gespeichert wird
   * alles mit einem Knopf; Spalten und Labels kommen live aus Deck. Bei mehreren Unternehmen (Core
   * 1.3.5, Stufe 6) hat jedes seine eigene Konfiguration: oben der Umschalter (mit Stand als Punkt),
   * darunter die des gewählten - seine Karten werden dort Tickets, nur seine Tickets gehen auf sein Board.
   */

  const INTERVALS = [1, 2, 5, 10, 15, 30, 60];

  let settings = $state<DeckSettings | null>(null);
  let board = $state<DeckBoard | null>(null);
  let boardError = $state('');
  let organizations = $state<{ id: string; name: string }[]>([]);
  let saving = $state(false);
  let syncing = $state(false);
  let switching = $state(false);

  /** Der Entwurf - erst „Speichern“ schreibt ihn. */
  let draft = $state({
    connection_id: '',
    board_id: null as number | null,
    stack_status: {} as Record<string, Status>,
    inbox_stack_id: null as number | null,
    interval_minutes: 5,
    ticket_label_id: null as number | null,
    cancelled_label_id: null as number | null,
    label_field: 'Organisations-URL',
    attachment_folder: 'Inbox',
    labels: {} as Record<number, string>
  });
  $effect(() => companies.ensure());

  onMount(async () => {
    try {
      [settings, organizations] = await Promise.all([loadDeckSettings(), loadOrganizations().catch(() => [])]);
      reset(settings);
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  function reset(from: DeckSettings) {
    draft = {
      connection_id: from.connection_id,
      board_id: from.board_id,
      stack_status: { ...from.stack_status },
      inbox_stack_id: from.inbox_stack_id,
      interval_minutes: from.interval_minutes,
      ticket_label_id: from.ticket_label_id,
      cancelled_label_id: from.cancelled_label_id,
      label_field: from.label_field,
      attachment_folder: from.attachment_folder,
      labels: Object.fromEntries(from.labels.map((l) => [l.label_id, l.organization_id ?? '']))
    };
  }

  /** Ein anderes Unternehmen: dessen Konfiguration laden (der Entwurf des bisherigen verfällt). */
  async function choose(companyId: string) {
    if (!settings || companyId === settings.company_id) return;
    switching = true;
    try {
      settings = await loadDeckSettings(companyId);
      reset(settings);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      switching = false;
    }
  }

  /** Der Stand eines Unternehmens als Punkt - Wort und letzter Abgleich im Tooltip. */
  function stateColor(state: CompanyState): string {
    if (state.last_error) return 'bg-destructive';
    return state.ready ? 'bg-success' : 'bg-muted-foreground/40';
  }
  function stateText(state: CompanyState): string {
    const word = state.last_error
      ? t('tickets.nextcloud_deck.state.error', { error: state.last_error })
      : t(state.ready ? 'tickets.nextcloud_deck.state.ready' : 'tickets.nextcloud_deck.state.off');
    const when = state.last_sync_at
      ? t('tickets.nextcloud_deck.state.last', { time: new Date(state.last_sync_at).toLocaleString(language.locale) })
      : '';
    return [state.company_name, word, when].filter(Boolean).join(' · ');
  }

  /** Mit Verbindung und Board: Boards, Spalten und Labels aus Deck. */
  $effect(() => {
    const connection = draft.connection_id;
    const boardId = draft.board_id;
    const companyId = settings?.company_id;
    board = null;
    boardError = '';
    if (!connection) return;
    loadBoard(connection, boardId, companyId)
      .then((result) => {
        if (connection !== draft.connection_id || boardId !== draft.board_id || companyId !== settings?.company_id) return;
        board = result;
        // Spalten ohne Zuordnung bekommen den Vorschlag nach ihrem Namen.
        for (const stack of result.stacks) {
          if (!draft.stack_status[String(stack.id)]) draft.stack_status[String(stack.id)] = stack.suggested;
        }
        // Labels ohne Zuordnung: die Organisation mit demselben Namen, wenn es eine gibt.
        for (const label of result.labels) {
          if (draft.labels[label.id] === undefined) {
            draft.labels[label.id] =
              label.suggested ?? organizations.find((o) => o.name.toLowerCase() === label.title.toLowerCase())?.id ?? '';
          }
        }
      })
      .catch((e) => (boardError = (e as Error).message));
  });

  async function save() {
    saving = true;
    try {
      const labels = customerLabels.map((l) => ({ label_id: l.id, title: l.title, organization_id: draft.labels[l.id] || null }));
      settings = await saveDeckSettings({
        connection_id: draft.connection_id,
        board_id: draft.board_id,
        board_title: board?.boards.find((b) => b.id === draft.board_id)?.title ?? '',
        stack_status: draft.stack_status,
        inbox_stack_id: draft.inbox_stack_id,
        interval_minutes: draft.interval_minutes,
        ticket_label_id: draft.ticket_label_id,
        cancelled_label_id: draft.cancelled_label_id,
        label_field: draft.label_field.trim(),
        attachment_folder: draft.attachment_folder.trim(),
        labels,
        company_id: settings?.company_id
      });
      reset(settings);
      toast.success(t('tickets.nextcloud_deck.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function sync() {
    syncing = true;
    try {
      const result = await syncNow(settings?.company_id);
      settings = result;
      if (result.run.state === 'done') toast.success(t('tickets.nextcloud_deck.synced', { result: result.run.result ?? '' }));
      else toast.error(result.run.error || t('tickets.nextcloud_deck.syncFailed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      syncing = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
  /** Die Labels, die Kunden sein können - ohne „Kundenfeedback“ und „Storniert“. */
  let customerLabels = $derived(
    (board?.labels ?? []).filter((l) => l.id !== draft.ticket_label_id && l.id !== draft.cancelled_label_id)
  );
  let ready = $derived(Boolean(settings?.connection_id && settings?.board_id));
  let inbox = $derived(draft.inbox_stack_id ?? board?.stacks.find((s) => draft.stack_status[String(s.id)] === 'open')?.id ?? null);
</script>

{#if !settings}
  <Skeleton class="h-48 w-full" />
{:else}
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-lg font-semibold tracking-tight">{t('tickets.nextcloud_deck.title')}</h2>
      <div class="flex gap-2">
        <Hint text={t('tickets.nextcloud_deck.syncNow')}>
          <Button variant="ghost" size="icon" onclick={sync} disabled={!ready || syncing} aria-label={t('tickets.nextcloud_deck.syncNow')}>
            <RefreshCw size={16} class={syncing ? 'animate-spin' : ''} />
          </Button>
        </Hint>
        <Button onclick={save} disabled={saving}>{t('common.save')}</Button>
      </div>
    </div>

    {#if companies.several && settings.companies.length > 1}
      <div class="relative flex flex-wrap gap-1" role="group" aria-label={t('tickets.nextcloud_deck.companies')}>
        <SelectionPill />
        {#each settings.companies as company (company.company_id)}
          <Hint text={stateText(company)}>
            <PillButton pressed={company.company_id === settings.company_id} disabled={switching} onclick={() => choose(company.company_id)}>
              <span class="inline-block size-2 shrink-0 rounded-full {stateColor(company)}" aria-hidden="true"></span>
              {company.company_name}
            </PillButton>
          </Hint>
        {/each}
      </div>
    {/if}

    <SettingsSection title={t('tickets.nextcloud_deck.connection.title')} description={t('tickets.nextcloud_deck.connection.hint')}>
      <div class="space-y-4">
        <ConnectionPicker kind="nextcloud" label={t('tickets.nextcloud_deck.connection.nextcloud')} bind:value={draft.connection_id} />
        {#if boardError}<p class="text-sm text-destructive">{boardError}</p>{/if}
        {#if board}
          <div class="space-y-1.5">
            <Label for="deck-board">{t('tickets.nextcloud_deck.board')}</Label>
            <select id="deck-board" class={selectClass} bind:value={draft.board_id}>
              <option value={null}>{t('tickets.nextcloud_deck.choose')}</option>
              {#each board.boards as option (option.id)}<option value={option.id}>{option.title}</option>{/each}
            </select>
          </div>
        {/if}
      </div>
    </SettingsSection>

    {#if board?.stacks.length}
      <SettingsSection title={t('tickets.nextcloud_deck.stacks.title')} description={t('tickets.nextcloud_deck.stacks.hint')}>
        <div class="space-y-3">
          {#each board.stacks as stack (stack.id)}
            <div class="grid grid-cols-[minmax(0,1fr)_10rem] items-center gap-3 text-sm">
              <span class="truncate">
                {stack.title} <span class="text-muted-foreground">· {t('tickets.nextcloud_deck.cards', { count: stack.cards })}</span>
                {#if inbox === stack.id}<span class="text-xs text-primary"> · {t('tickets.nextcloud_deck.inbox')}</span>{/if}
              </span>
              <select class={selectClass} bind:value={draft.stack_status[String(stack.id)]} aria-label={stack.title}>
                {#each settings.statuses as status (status)}<option value={status}>{t(`tickets.nextcloud_deck.status.${status}`)}</option>{/each}
              </select>
            </div>
          {/each}
          <div class="space-y-1.5">
            <Label for="deck-inbox">{t('tickets.nextcloud_deck.inboxLabel')}</Label>
            <select id="deck-inbox" class={selectClass} bind:value={draft.inbox_stack_id}>
              <option value={null}>{t('tickets.nextcloud_deck.inboxAuto')}</option>
              {#each board.stacks as stack (stack.id)}<option value={stack.id}>{stack.title}</option>{/each}
            </select>
          </div>
        </div>
      </SettingsSection>
    {/if}

    {#if board?.labels.length}
      <SettingsSection title={t('tickets.nextcloud_deck.special.title')} description={t('tickets.nextcloud_deck.special.hint')}>
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="deck-ticket-label">{t('tickets.nextcloud_deck.special.ticket')}</Label>
            <select id="deck-ticket-label" class={selectClass} bind:value={draft.ticket_label_id}>
              <option value={null}>{t('tickets.nextcloud_deck.special.none')}</option>
              {#each board.labels as label (label.id)}<option value={label.id}>{label.title}</option>{/each}
            </select>
          </div>
          <div class="space-y-1.5">
            <Label for="deck-cancel-label">{t('tickets.nextcloud_deck.special.cancelled')}</Label>
            <select id="deck-cancel-label" class={selectClass} bind:value={draft.cancelled_label_id}>
              <option value={null}>{t('tickets.nextcloud_deck.special.none')}</option>
              {#each board.labels as label (label.id)}<option value={label.id}>{label.title}</option>{/each}
            </select>
          </div>
          <div class="space-y-1.5 sm:col-span-2">
            <Label for="deck-label-field">{t('tickets.nextcloud_deck.special.field')}</Label>
            <Input id="deck-label-field" bind:value={draft.label_field} placeholder="Organisations-URL" />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title={t('tickets.nextcloud_deck.labels.title')} description={t('tickets.nextcloud_deck.labels.hint')}>
        <div class="space-y-3">
          {#each customerLabels as label (label.id)}
            <div class="grid grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] items-center gap-3 text-sm">
              <span class="flex min-w-0 items-center gap-2">
                <span class="size-3 shrink-0 rounded-sm" style="background: #{label.color}" aria-hidden="true"></span>
                <span class="truncate">{label.title}</span>
              </span>
              <select class={selectClass} bind:value={draft.labels[label.id]} aria-label={label.title}>
                <option value="">{t('tickets.nextcloud_deck.labels.internal')}</option>
                {#each organizations as org (org.id)}<option value={org.id}>{org.name}</option>{/each}
              </select>
            </div>
          {/each}
        </div>
      </SettingsSection>
    {/if}

    <SettingsSection title={t('tickets.nextcloud_deck.attachments.title')}>
      <div class="space-y-1.5">
        <Label for="deck-attachment-folder" class="flex items-center gap-1">
          {t('tickets.nextcloud_deck.attachments.folder')}<InfoHint text={t('tickets.nextcloud_deck.attachments.hint')} />
        </Label>
        <Input id="deck-attachment-folder" bind:value={draft.attachment_folder} placeholder="Inbox" maxlength={100} />
      </div>
    </SettingsSection>

    <SettingsSection title={t('tickets.nextcloud_deck.sync.title')} description={t('tickets.nextcloud_deck.sync.hint')}>
      <div class="space-y-4">
        <div class="space-y-1.5">
          <Label for="deck-interval">{t('tickets.nextcloud_deck.interval')}</Label>
          <select id="deck-interval" class={selectClass} bind:value={draft.interval_minutes}>
            {#each INTERVALS as minutes (minutes)}<option value={minutes}>{t('tickets.nextcloud_deck.minutes', { count: minutes })}</option>{/each}
          </select>
        </div>
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt class="text-muted-foreground">{t('tickets.nextcloud_deck.lastSync')}</dt>
          <dd>{settings.last_sync_at ? new Date(settings.last_sync_at).toLocaleString(language.locale) : '–'}</dd>
          {#if settings.last_report.cards !== undefined}
            <dt class="text-muted-foreground">{t('tickets.nextcloud_deck.report')}</dt>
            <dd>{t('tickets.nextcloud_deck.reportValue', {
              cards: settings.last_report.cards ?? 0,
              created: settings.last_report.created ?? 0,
              comments: settings.last_report.comments ?? 0
            })}</dd>
          {/if}
          {#if settings.pending}
            <dt class="text-muted-foreground">{t('tickets.nextcloud_deck.pending')}</dt>
            <dd>
              {settings.pending}{#if settings.pending_attachments}
                · {t('tickets.nextcloud_deck.attachments.pending', { count: settings.pending_attachments })}{/if}
            </dd>
          {/if}
        </dl>
        {#if settings.last_error}<p class="text-sm text-destructive">{settings.last_error}</p>{/if}
      </div>
    </SettingsSection>
  </div>
{/if}
