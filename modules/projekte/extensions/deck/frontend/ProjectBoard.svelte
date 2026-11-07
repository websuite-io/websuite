<!--
  „Nextcloud Deck“ unter „Verbindungen“ auf der Projektseite (Platz `projekte.project.links`): das verknüpfte
  Board als Link (↗). Administratoren wählen es mit dem Stift: Verbindung (bei mehr als einer) und Board aus
  Deck, „– kein Board –“ löst es. Ohne Board sehen andere nichts.
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { ExternalLink, Kanban, Pencil } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LinkSection } from '#modules/projekte/public/index.ts';
  import { ensureBoard, loadBoards, projectBoards, saveBoard, type BoardChoices } from './api.svelte';

  let { projectId }: { projectId: string } = $props();

  let editing = $state(false);
  let busy = $state(false);
  let choices = $state<BoardChoices | null>(null);
  let draft = $state({ connection_id: '', board_id: '' });

  $effect(() => {
    editing = false;
    void ensureBoard(projectId);
  });

  let deck = $derived(projectBoards[projectId]);
  let board = $derived(deck?.board ?? null);
  let href = $derived(safeHref(board?.url));

  async function fetchBoards(connectionId: string) {
    busy = true;
    try {
      choices = await loadBoards(connectionId);
      draft.connection_id = connectionId;
    } catch (e) {
      toast.error(t('projekte.deck.boardsFailed'), { description: (e as Error).message });
      choices = null;
      editing = false;
    } finally {
      busy = false;
    }
  }

  function edit() {
    editing = true;
    draft = { connection_id: board?.connection_id ?? '', board_id: board ? String(board.id) : '' };
    void fetchBoards(draft.connection_id);
  }

  async function save() {
    busy = true;
    try {
      const saved = await saveBoard(projectId, {
        connection_id: draft.connection_id,
        board_id: draft.board_id ? Number(draft.board_id) : null
      });
      editing = false;
      toast.success(saved.board ? t('projekte.deck.linked', { title: saved.board.title }) : t('projekte.deck.unlinked'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

{#if deck && (board || deck.can_edit)}
  <LinkSection title={t('projekte.deck.title')} icon={Kanban}>
    {#snippet action()}
      {#if deck.can_edit && !editing}
        <Hint text={t('projekte.deck.choose')}>
          <Button variant="ghost" size="icon-sm" onclick={edit} aria-label={t('projekte.deck.choose')}><Pencil /></Button>
        </Hint>
      {/if}
    {/snippet}
    {#if editing}
      <form class="space-y-4 rounded-md border bg-muted/40 p-3" onsubmit={(e) => (e.preventDefault(), save())}>
        {#if choices && choices.connections.length > 1}
          <div class="space-y-1.5">
            <Label for="deck-connection-{projectId}">{t('projekte.deck.connection')}</Label>
            <select
              id="deck-connection-{projectId}"
              class={selectClass}
              value={draft.connection_id || choices.connection_id}
              onchange={(e) => {
                draft.board_id = '';
                void fetchBoards(e.currentTarget.value);
              }}
            >
              {#each choices.connections as connection (connection.id)}<option value={connection.id}>{connection.label}</option>{/each}
            </select>
          </div>
        {/if}
        <div class="space-y-1.5">
          <Label for="deck-board-{projectId}">{t('projekte.deck.board')}</Label>
          <select id="deck-board-{projectId}" class={selectClass} bind:value={draft.board_id} disabled={!choices}>
            <option value="">{t('projekte.deck.none')}</option>
            {#each choices?.boards ?? [] as option (option.id)}<option value={String(option.id)}>{option.title}</option>{/each}
          </select>
        </div>
        <div class="flex justify-end gap-2">
          <Button type="button" variant="ghost" size="sm" onclick={() => (editing = false)}>{t('common.cancel')}</Button>
          <Button type="submit" variant="outline" size="sm" disabled={busy || !choices}>{t('common.save')}</Button>
        </div>
      </form>
    {:else if board && href}
      <a href={href} target="_blank" rel="noopener noreferrer" class="flex min-w-0 items-center gap-1 text-sm hover:underline">
        <span class="truncate">{board.title}</span><ExternalLink size={14} class="shrink-0 text-muted-foreground" />
      </a>
    {:else if board}
      <p class="truncate text-sm">{board.title}</p>
    {:else}
      <p class="text-sm text-muted-foreground">{t('projekte.deck.noBoard')}</p>
    {/if}
  </LinkSection>
{/if}
