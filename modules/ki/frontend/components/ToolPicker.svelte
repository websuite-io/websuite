<script lang="ts">
  import { onMount } from 'svelte';
  import { Wrench } from '@lucide/svelte';
  import PillButton from '#core/design/PillButton.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ToolConnection } from '../api';
  import { kiState, type ChatSession } from '../session.svelte';

  /**
   * Welche MCP-Verbindungen in diesem Chat mitlaufen (KI 0.4) - eine Reihe Umschalter über der
   * Eingabe, mehrere zugleich wählbar. Neu ist keine gewählt: jedes Werkzeug kostet in jeder Frage
   * Tokens. Ohne Verbindung mit Werkzeugen für das Konto steht hier nichts.
   */
  let { session }: { session: ChatSession } = $props();

  onMount(() => {
    void kiState.ensureTools();
  });

  const list = $derived(kiState.toolConnections ?? []);

  function hint(connection: ToolConnection): string {
    const names = connection.tools.map((tool) => tool.title || tool.name).join(', ');
    return t('ki.tools.connectionHint', { count: connection.tools.length, names });
  }
</script>

{#if list.length}
  <div class="flex min-w-0 items-center gap-1 overflow-x-auto" role="group" aria-label={t('ki.tools.label')}>
    <Hint text={t('ki.tools.hint')}>
      <span class="flex size-8 shrink-0 items-center justify-center text-muted-foreground" role="img" aria-label={t('ki.tools.label')}>
        <Wrench class="size-4" />
      </span>
    </Hint>
    {#each list as connection (connection.id)}
      {@const on = session.connections.includes(connection.id)}
      <Hint text={hint(connection)}>
        <PillButton
          pressed={on}
          disabled={session.busy}
          onclick={() => session.toggleConnection(connection.id)}
          class="border {on ? 'border-foreground/15 bg-foreground/[0.06]' : 'border-transparent'}"
        >
          {connection.label}
        </PillButton>
      </Hint>
    {/each}
  </div>
{/if}
