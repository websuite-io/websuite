<script lang="ts" generics="T extends TimelineTask">
  import { toast } from 'svelte-sonner';
  import { db } from '#core/api/db.ts';
  import Hint from '#core/design/Hint.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { buildTimeline, dragDays, shifted, type Bar, type TimelineMilestone, type TimelineTask } from './timeline';

  /**
   * Der Zeitplan eines Projekts (Platz `projekte.project.timeline`): je Aufgabe ein Balken von Beginn
   * bis Frist, oben die Meilensteine als Raute, eine Linie für heute. Ziehen verschiebt Beginn und
   * Frist um ganze Tage, mit der Tastatur die Pfeiltasten; ein Klick öffnet die Aufgabe. Auf dem Handy
   * steht der Titel über dem Balken.
   */
  let {
    tasks,
    milestones,
    onopen,
    onchange
  }: {
    tasks: T[];
    milestones: TimelineMilestone[];
    onopen: (task: T) => void;
    onchange: () => void;
  } = $props();

  const today = new Date().toISOString().slice(0, 10);
  let plan = $derived(buildTimeline(tasks, milestones, today));

  /** Beim Ziehen: welche Aufgabe, wo es anfing, wie viele Tage bisher. */
  let drag = $state<{ id: string; x: number; width: number; days: number; moved: boolean } | null>(null);

  const short = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale, { day: 'numeric', month: 'short' });
  const long = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale);
  const offset = (bar: Bar<T>) => (drag?.id === bar.task.id && plan.days ? (drag.days / plan.days) * 100 : 0);

  async function move(task: T, days: number) {
    if (!days) return;
    const patch = shifted(task, days);
    const { error } = await db.from('projekte_tasks').update(patch).eq('id', task.id).select();
    if (error) toast.error(error.message);
    else {
      const s = { start: patch.start_date ?? patch.due_date ?? '', end: patch.due_date ?? patch.start_date ?? '' };
      toast.success(t('projekte.gantt.moved', { title: task.title, from: long(s.start), to: long(s.end) }));
    }
    onchange();
  }

  function down(event: PointerEvent, bar: Bar<T>) {
    if (event.button !== 0) return;
    const track = (event.currentTarget as HTMLElement).closest('[data-track]');
    drag = { id: bar.task.id, x: event.clientX, width: track?.clientWidth ?? 0, days: 0, moved: false };
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
  }

  function over(event: PointerEvent) {
    if (!drag) return;
    const pixels = event.clientX - drag.x;
    drag.days = dragDays(pixels, drag.width, plan.days);
    if (Math.abs(pixels) > 4) drag.moved = true;
  }

  function up(bar: Bar<T>) {
    if (!drag) return;
    const { days, moved } = drag;
    drag = null;
    if (moved) void move(bar.task, days);
    else onopen(bar.task);
  }

  function key(event: KeyboardEvent, bar: Bar<T>) {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      void move(bar.task, event.key === 'ArrowLeft' ? -1 : 1);
    }
  }
</script>

{#if !plan.bars.length && !plan.marks.length}
  <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('projekte.gantt.empty')}</p>
{:else}
  <div class="space-y-2 text-sm">
    <!-- Kopf: Wochen oder Monate über der Spur. -->
    <div class="grid grid-cols-1 gap-x-3 sm:grid-cols-[10rem_minmax(0,1fr)]">
      <span class="hidden sm:block"></span>
      <div class="relative h-5 text-xs text-muted-foreground" aria-hidden="true">
        {#each plan.ticks as tick (tick.day)}
          <span class="absolute top-0 border-l pl-1 whitespace-nowrap" style="left: {tick.left}%">{short(tick.day)}</span>
        {/each}
      </div>
    </div>

    {#if plan.marks.length}
      <div class="grid grid-cols-1 items-center gap-x-3 sm:grid-cols-[10rem_minmax(0,1fr)]">
        <span class="truncate text-xs text-muted-foreground">{t('projekte.gantt.milestones')}</span>
        <div class="relative h-6 rounded-sm bg-muted/40">
          {#each plan.marks as mark (mark.milestone.id)}
            <div class="absolute top-1/2 -translate-x-1/2 -translate-y-1/2" style="left: {mark.left}%">
              <Hint text={`${mark.milestone.title} · ${long(mark.day)}`}>
                <span
                  class="m-1 block size-3 rotate-45 {mark.milestone.done ? 'bg-muted-foreground' : 'bg-foreground'}"
                  role="img"
                  aria-label={`${mark.milestone.title} · ${long(mark.day)}`}
                ></span>
              </Hint>
            </div>
          {/each}
        </div>
      </div>
    {/if}

    <ul class="space-y-2">
      {#each plan.bars as bar (bar.task.id)}
        <li class="grid grid-cols-1 items-center gap-x-3 gap-y-0.5 sm:grid-cols-[10rem_minmax(0,1fr)]">
          <span class="truncate text-xs {bar.task.done ? 'text-muted-foreground line-through' : ''}">{bar.task.title}</span>
          <div class="relative h-6 rounded-sm bg-muted/40" data-track>
            {#if plan.today !== null}
              <span class="absolute inset-y-0 w-px bg-destructive/60" style="left: {plan.today}%" aria-hidden="true"></span>
            {/if}
            <!-- Der Hinweis braucht einen Auslöser in Balkengröße: die Hülle steht, der Knopf füllt sie. -->
            <div class="absolute inset-y-0.5 grid min-w-2" style="left: {bar.left + offset(bar)}%; width: {bar.width}%">
            <Hint text={t('projekte.gantt.barHint')}>
              <button
                type="button"
                class="flex-1 cursor-grab touch-none rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none
                  {bar.task.done ? 'bg-muted-foreground/50' : bar.overdue ? 'bg-destructive' : 'bg-primary'}
                  {drag?.id === bar.task.id ? 'cursor-grabbing opacity-70' : ''}"
                aria-label={t('projekte.gantt.bar', { title: bar.task.title, from: long(bar.start), to: long(bar.end) })}
                onpointerdown={(e) => down(e, bar)}
                onpointermove={over}
                onpointerup={() => up(bar)}
                onpointercancel={() => (drag = null)}
                onclick={(e) => {
                  // Ohne Zeiger (Tastatur, Screenreader) kommt nur `click` - dann öffnen.
                  if (e.detail === 0) onopen(bar.task);
                }}
                onkeydown={(e) => key(e, bar)}
              ></button>
            </Hint>
            </div>
          </div>
        </li>
      {/each}
    </ul>

    {#if plan.undated}
      <p class="text-xs text-muted-foreground">{t('projekte.gantt.undated', { n: plan.undated })}</p>
    {/if}
  </div>
{/if}
