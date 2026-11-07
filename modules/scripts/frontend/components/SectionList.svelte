<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ScriptSection } from '#modules/scripts/frontend/types.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import SectionEditor from '#modules/scripts/frontend/components/SectionEditor.svelte';
  import ScriptText from '#modules/scripts/frontend/components/ScriptText.svelte';
  import { formatSeconds, sizeHint, spokenSeconds } from '#modules/scripts/frontend/lib/chunkSize.ts';
  import {
    Check,
    ChevronDown,
    ChevronUp,
    Flag,
    GripVertical,
    Pencil,
    Plus,
    Trash2
  } from '@lucide/svelte';

  /**
   * The script, as it reads - with editing as a deliberate step.
   *
   * Two things this is not, both of which it used to be. It is not a stack of
   * cards each holding an open textarea, its own copy of the same help text
   * and its own preview: ten passages were ten screens of form, and reading
   * the script back was impossible. And it is not a list you can only append
   * to - the order is something you change here, not something you retype.
   *
   * It wears the same card as the overview, deliberately: the two pages show
   * the same passages, and a passage that looks like one thing while reading
   * and another while editing is one more thing to recognise.
   */
  interface Props {
    sections: ScriptSection[];
    rootId?: string | null;
    /** Insert a new passage at this index (0 = before the first). */
    oninsert: (index: number) => void;
    onmove: (from: number, to: number) => void;
    ondelete: (id: string) => void;
    onsetroot?: (id: string) => void;
    onsplit?: (id: string, at: number) => void;
    /** Off for a script that is settled - see `Script.notes_enabled`. */
    notesEnabled?: boolean;
    /** Telefonskript: Abschnitte können eine Bedeutung beim Anruf tragen. */
    phone?: boolean;
    onchange?: () => void;
  }

  let {
    sections = $bindable(),
    rootId = null,
    oninsert,
    onmove,
    ondelete,
    onsetroot,
    onsplit,
    notesEnabled = true,
    phone = false,
    onchange
  }: Props = $props();

  /** Which passages are open for editing. Several at once is allowed -
   *  comparing two is exactly what you do when you split one. */
  let editing = $state(new Set<string>());
  let dragging = $state<number | null>(null);
  let dropTarget = $state<number | null>(null);

  export function edit(id: string) {
    editing = new Set([...editing, id]);
  }

  function toggleEdit(id: string) {
    const next = new Set(editing);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    editing = next;
  }

  function onDragStart(event: DragEvent, index: number) {
    dragging = index;
    event.dataTransfer?.setData('text/plain', String(index));
    if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move';
  }

  function onDragOver(event: DragEvent, index: number) {
    if (dragging === null) return;
    event.preventDefault();
    dropTarget = index;
  }

  function onDrop(event: DragEvent, index: number) {
    event.preventDefault();
    if (dragging !== null && dragging !== index) onmove(dragging, index);
    dragging = null;
    dropTarget = null;
  }
</script>

<div>
  {#each sections as section, index (section.id)}
    <!-- The insert point above every passage. Putting one between two others
         used to mean adding at the end and moving the texts up by hand. -->
    {@render insertPoint(index)}

    {@const open = editing.has(section.id)}
    <div
      role="group"
      aria-label={t('scripts.c.section', { n: index + 1 })}
      class={dragging === index ? 'opacity-40' : ''}
      ondragover={(event) => onDragOver(event, index)}
      ondrop={(event) => onDrop(event, index)}
    >
      <div
        class="group space-y-2 rounded-lg border bg-card p-4 transition-colors sm:p-5 {dropTarget === index &&
        dragging !== index
          ? 'border-primary'
          : open
            ? 'border-primary/40'
            : ''}"
      >
        <div>
          <div class="flex items-center justify-between gap-3">
            <div class="flex min-w-0 flex-1 items-center gap-2.5">
              <!-- svelte-ignore a11y_no_static_element_interactions -->
              <div
                class="flex size-6 shrink-0 cursor-grab items-center justify-center rounded-md bg-muted text-xs font-medium tabular-nums text-muted-foreground active:cursor-grabbing"
                draggable="true"
                ondragstart={(event) => onDragStart(event, index)}
                ondragend={() => {
                  dragging = null;
                  dropTarget = null;
                }}
                title={t('scripts.ui.zumVerschiebenZiehen')}
              >
                <!-- The number doubles as the grip, so dragging has an
                     obvious place to grab without a second control. -->
                <span class="group-hover:hidden">{index + 1}</span>
                <GripVertical size={13} class="hidden group-hover:block" />
              </div>

              <div class="min-w-0 flex-1 space-y-1">
                {#if open}
                  <Input
                    bind:value={section.title}
                    placeholder={t('scripts.ui.nameZBBedarf')}
                    aria-label={t('scripts.ui.nameDesAbschnitts')}
                    class="h-8 font-medium"
                    oninput={() => onchange?.()}
                  />
                {:else}
                  <h3 class="flex items-center gap-1.5 truncate text-sm font-medium">
                    {#if rootId === section.id}
                      <span title={t('scripts.ui.einstiegDesSkripts')}>
                        <Flag size={13} class="shrink-0 text-primary" />
                      </span>
                    {/if}
                    {section.title?.trim() || t('scripts.c.section', { n: index + 1 })}
                  </h3>
                {/if}
              </div>
            </div>

            <div class="flex shrink-0 items-center gap-1.5">
              {@render lengthBadge(section)}

              <!-- Only the pencil is always there; the rest slides in on hover,
                   so reading the script is not reading a toolbar - and takes no
                   room while hidden. -->
              <div
                class="grid grid-cols-[0fr] opacity-0 transition-[grid-template-columns,opacity] duration-200 ease-in-out motion-reduce:transition-none group-focus-within:grid-cols-[1fr] group-focus-within:opacity-100 group-hover:grid-cols-[1fr] group-hover:opacity-100"
              >
              <div class="flex min-w-0 items-center overflow-hidden">
                <Button
                  variant="ghost"
                  size="sm"
                  class="px-1.5"
                  disabled={index === 0}
                  onclick={() => onmove(index, index - 1)}
                  title={t('scripts.ui.nachOben')}
                >
                  <ChevronUp size={15} />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  class="px-1.5"
                  disabled={index === sections.length - 1}
                  onclick={() => onmove(index, index + 1)}
                  title={t('scripts.ui.nachUnten')}
                >
                  <ChevronDown size={15} />
                </Button>
                {#if onsetroot && rootId !== section.id}
                  <Button
                    variant="ghost"
                    size="sm"
                    class="px-1.5"
                    onclick={() => onsetroot(section.id)}
                    title={t('scripts.ui.alsEinstiegFestlegen')}
                  >
                    <Flag size={15} />
                  </Button>
                {/if}
                <Button
                  variant="ghost"
                  size="sm"
                  class="px-1.5 hover:bg-destructive/10 hover:text-destructive"
                  onclick={() => ondelete(section.id)}
                  title={t('scripts.ui.loeschen')}
                >
                  <Trash2 size={15} />
                </Button>
              </div>
              </div>

              <Button
                variant={open ? 'outline' : 'ghost'}
                size="sm"
                onclick={() => toggleEdit(section.id)}
                title={open ? t('scripts.ui.bearbeitenBeenden') : t('scripts.ui.bearbeiten')}
              >
                {#if open}
                  <Check size={15} class="mr-1" />{t('scripts.c.done')}
                {:else}
                  <Pencil size={15} />
                {/if}
              </Button>
            </div>
          </div>
        </div>

        <div>
          {#if open}
            <SectionEditor
              bind:section={sections[index]}
              onsplit={onsplit ? (at) => onsplit(section.id, at) : undefined}
              {notesEnabled}
              {phone}
              {onchange}
            />
          {:else}
            <div class="text-sm text-muted-foreground">
              <ScriptText text={section.section_text} />
            </div>
          {/if}
        </div>
      </div>
    </div>
  {/each}

  {@render insertPoint(sections.length)}
</div>

{#snippet insertPoint(index: number)}
  <!--
    Fixed height, always. The first version grew on hover, so moving the
    mouse down the list pushed every passage below it a few pixels - reading
    turned into a twitching page. Nothing here changes size; only the button
    fades in, positioned over the gap rather than inside its flow.
  -->
  <div class="group/insert relative h-6">
    <button
      type="button"
      class="absolute inset-0 flex items-center justify-center opacity-0 transition-opacity hover:opacity-100 focus-visible:opacity-100 group-hover/insert:opacity-100"
      onclick={() => oninsert(index)}
      aria-label={t('scripts.ui.hierEinenAbschnittEinfuegen')}
    >
      <span
        class="inline-flex items-center gap-1 rounded-full border bg-background px-2 py-0.5 text-xs text-muted-foreground"
      >
        <Plus size={12} /> {t('scripts.c.tree.addSection')}
      </span>
    </button>
  </div>
{/snippet}

{#snippet lengthBadge(section: ScriptSection)}
  {@const seconds = spokenSeconds(section.section_text)}
  {@const hint = sizeHint(section.section_text)}
  {#if seconds > 0}
    <!-- Just the number. What it means, and what to do about it, belongs in
         the editor where it can be acted on - not as a sentence you can only
         read past. -->
    <Badge
      variant="outline"
      class={hint === 'long'
        ? 'border-warning-border text-warning-subtle-foreground'
        : 'text-muted-foreground'}
      title={hint === 'long'
        ? t('scripts.ui.langEinAbschnittSollteEin')
        : t('scripts.ui.gesprocheneLaenge')}
    >
      {formatSeconds(seconds)}
    </Badge>
  {/if}
{/snippet}
