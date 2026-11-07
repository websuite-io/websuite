<script lang="ts">
  import type { WindowProps } from '#core/shell/windows.ts';
  import { ChatSession } from '../session.svelte';
  import ChatPanel from './ChatPanel.svelte';

  /**
   * Der Chat als Fenster (Fensterart `ki.chat`, gezeichnet vom Desktop) - neben der Arbeit, zum
   * Verschieben und Grösserziehen. Eine eigene Sitzung; der Titel folgt der Unterhaltung.
   */
  let { params, setTitle }: WindowProps<{ conversation?: string | null }> = $props();

  // svelte-ignore state_referenced_locally
  const session = new ChatSession(params.conversation ?? null);

  $effect(() => {
    if (session.title) setTitle(session.title);
  });
</script>

<div class="h-full bg-background p-3">
  <ChatPanel {session} tools />
</div>
