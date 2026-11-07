<!--
  Eine eigene Aufgabenliste - echte Daten: sie steht in den Einstellungen dieses
  Widgets und wird mit der Anordnung am Konto gespeichert (`setConfig`).
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { X } from '@lucide/svelte';

  interface Task {
    id: string;
    text: string;
    done: boolean;
  }

  let { config, setConfig, report }: WidgetProps<{ tasks?: Task[] }> = $props();
  /** Eine Liste aus einer Datei (Dashboard als YAML) hat vielleicht keine oder doppelte Kennungen. */
  function normalize(list: unknown): Task[] {
    if (!Array.isArray(list)) return [];
    const seen = new Set<string>();
    return list
      .filter((x): x is Task => !!x && typeof x === 'object' && typeof (x as Task).text === 'string')
      .map((x, i) => {
        const id = typeof x.id === 'string' && x.id && !seen.has(x.id) ? x.id : `t-${i}`;
        seen.add(id);
        return { ...x, id, done: x.done === true };
      });
  }
  const tasks = $derived(normalize(config.tasks));
  let draft = $state('');

  $effect(() => {
    const open = tasks.filter((t) => !t.done).length;
    report(tasks.length ? { tone: open ? 'neutral' : 'ok', label: open ? t('dashboard.w.tasks.open', { count: open }) : t('dashboard.w.tasks.allDone') } : null);
  });

  function add(event: SubmitEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;
    setConfig({ tasks: [...tasks, { id: crypto.randomUUID(), text, done: false }] });
    draft = '';
  }
</script>

<div class="flex h-full flex-col gap-2">
  <ScrollArea class="min-h-0 flex-1">
    {#if tasks.length === 0}
      <p class="text-sm text-muted-foreground">{t('dashboard.w.tasks.none')}</p>
    {:else}
      <ul class="space-y-1 pr-2">
        {#each tasks as task (task.id)}
          <li class="group flex items-center gap-2 text-sm">
            <Checkbox
              checked={task.done}
              aria-label={task.text}
              onCheckedChange={(done) =>
                setConfig({ tasks: tasks.map((t) => (t.id === task.id ? { ...t, done: done === true } : t)) })}
            />
            <span class="min-w-0 flex-1 truncate {task.done ? 'text-muted-foreground line-through' : ''}">{task.text}</span>
            <button
              type="button"
              class="rounded p-0.5 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 hover:text-foreground focus-visible:opacity-100"
              aria-label={t('dashboard.w.tasks.remove', { text: task.text })}
              onclick={() => setConfig({ tasks: tasks.filter((t) => t.id !== task.id) })}
            >
              <X class="size-3.5" />
            </button>
          </li>
        {/each}
      </ul>
    {/if}
  </ScrollArea>
  <form onsubmit={add}>
    <Input bind:value={draft} placeholder={t('dashboard.w.tasks.new')} class="h-8 text-sm" aria-label={t('dashboard.w.tasks.newLabel')} />
  </form>
</div>
