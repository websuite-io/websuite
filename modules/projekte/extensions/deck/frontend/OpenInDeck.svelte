<!--
  „In Deck öffnen“ (Plätze `projekte.milestone.open` und `projekte.task.open`): öffnet das Board des Projekts in
  Nextcloud Deck, in einem neuen Tab - an der Aufgabe mit Abgleich (0.2) direkt ihre Karte. Am Meilenstein ein
  Knopf mit Text, an der Aufgabe nur das Symbol. Ohne verknüpftes Board erscheint nichts. Die Adressen baut der
  Server aus der Verbindung; hier gehen sie noch durch `safeHref`.
-->
<script lang="ts">
  import { ExternalLink, Kanban } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ensureBoard, projectBoards } from './api.svelte';

  let { projectId, task }: { projectId: string; task?: { id?: string } } = $props();

  // An der Aufgabe frisch: ihre Karte entsteht erst beim Speichern.
  $effect(() => {
    if (projectId) void ensureBoard(projectId, Boolean(task?.id));
  });

  let deck = $derived(projectBoards[projectId]);
  let href = $derived(safeHref((task?.id && deck?.cards?.[task.id]) || deck?.board?.url));
  let label = $derived(t('projekte.deck.open'));
</script>

{#if href}
  {#if task}
    <Hint text={label}>
      <Button variant="ghost" size="icon" {href} target="_blank" rel="noopener noreferrer" aria-label={label}><Kanban size={16} /></Button>
    </Hint>
  {:else}
    <Button variant="outline" size="sm" {href} target="_blank" rel="noopener noreferrer">
      <Kanban />{label}<ExternalLink class="text-muted-foreground" />
    </Button>
  {/if}
{/if}
