<script lang="ts">
  import type { WindowProps } from '#core/shell/windows.ts';
  import { onMount } from 'svelte';
  import TaskCenter from '#modules/libreworkspace/frontend/ws/components/TaskCenter.svelte';
  import { taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

  /** Das Aufgaben-Center - Fensterart `libreworkspace.tasks`, ohne Desktop die Seite „Aufgaben“. */
  // Die Props einer Fensterart; das Aufgaben-Center braucht keine davon.
  let {}: WindowProps = $props();

  // Im WebSuite-Frontend schaltete die Statusleiste die Abfrage ein - die gibt es hier nicht.
  onMount(() => taskStore.enable(true));
</script>

<div class="h-full overflow-auto">
  <TaskCenter />
</div>
