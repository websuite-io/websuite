<script lang="ts">
  import { ArrowDown, ArrowUp, Ellipsis, FolderInput, GripVertical, Info, Trash2 } from '@lucide/svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { KINDS, type DraftQuestion, type Section } from './logic';

  /**
   * Eine Frage einer Bausteinart als schlichte Zeile, wie ein Abschnitt im Skript: die Frage direkt
   * bearbeitbar, darunter klein Art und Pflicht. Hinweis, Verschieben (auch in einen anderen Bereich) und
   * Entfernen stehen im ⋯-Menü; der Hinweis erscheint nur, wenn es einen gibt. Die Nummer ist der Griff
   * zum Ziehen. Die Auswahl einer Frage „Auswahl“ steht als Text (je Zeile eine) in `choicesText`.
   */
  interface Props {
    question: DraftQuestion;
    index: number;
    count: number;
    sections: { section: Section; label: string }[];
    dragging: boolean;
    dropTarget: boolean;
    onmove: (direction: -1 | 1) => void;
    onsection: (sectionId: string) => void;
    onremove: () => void;
    ondragstart: (event: DragEvent) => void;
    ondragend: () => void;
    ondragover: (event: DragEvent) => void;
    ondrop: (event: DragEvent) => void;
  }

  let { question = $bindable(), index, count, sections, dragging, dropTarget, onmove, onsection, onremove, ondragstart, ondragend, ondragover, ondrop }: Props =
    $props();

  const field = (name: string) => `q-${question.id}-${name}`;
  let others = $derived(sections.filter((s) => s.section.id !== question.section));
  let showHelp = $state(false);

  function editHelp() {
    showHelp = true;
    requestAnimationFrame(() => document.getElementById(field('help'))?.focus());
  }

  const plain = 'w-full min-w-0 bg-transparent outline-none placeholder:text-muted-foreground/70';
</script>

<li
  aria-label={question.label || t('projekte.bausteine.types.question')}
  class="group flex items-start gap-2.5 py-3 transition-colors {dragging ? 'opacity-40' : ''} {dropTarget ? 'rounded-md bg-primary/5' : ''}"
  {ondragover}
  {ondrop}
>
  <!-- Die Nummer ist zugleich der Griff zum Ziehen (wie im Modul Skript). -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="mt-0.5 flex size-6 shrink-0 cursor-grab items-center justify-center rounded-md text-xs tabular-nums text-muted-foreground hover:bg-muted active:cursor-grabbing"
    draggable="true"
    {ondragstart}
    {ondragend}
    aria-hidden="true"
  >
    <span class="group-hover:hidden">{index + 1}</span>
    <GripVertical size={13} class="hidden group-hover:block" />
  </div>
  <div class="min-w-0 flex-1 space-y-1.5">
    <input
      id={field('label')}
      class="{plain} text-sm font-medium"
      bind:value={question.label}
      maxlength={200}
      placeholder={t('projekte.bausteine.types.questionPlaceholder')}
      aria-label={t('projekte.bausteine.types.question')}
    />
    {#if question.help || showHelp}
      <input
        id={field('help')}
        class="{plain} text-xs text-muted-foreground"
        bind:value={question.help}
        maxlength={500}
        placeholder={t('projekte.bausteine.types.help')}
        aria-label={t('projekte.bausteine.types.help')}
      />
    {/if}
    {#if question.kind === 'choice'}
      <Textarea
        id={field('choices')}
        rows={2}
        class="min-h-9 text-sm"
        placeholder={t('projekte.bausteine.types.choices')}
        aria-label={t('projekte.bausteine.types.choices')}
        bind:value={question.choicesText}
      />
    {/if}
    <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
      <select
        id={field('kind')}
        class="-ml-1 h-7 rounded-md bg-transparent px-1 text-xs hover:bg-muted focus-visible:outline-2"
        aria-label={t('projekte.bausteine.types.kind')}
        bind:value={question.kind}
      >
        {#each KINDS as kind (kind)}<option value={kind}>{t(`projekte.bausteine.kind.${kind}`)}</option>{/each}
      </select>
      <label for={field('required')} class="flex items-center gap-1.5">
        <Checkbox id={field('required')} checked={question.required} onCheckedChange={(on) => (question.required = on === true)} />
        {t('projekte.bausteine.types.required')}
      </label>
    </div>
  </div>
  <DropdownMenu.Root>
    <DropdownMenu.Trigger>
      {#snippet child({ props })}
        <Button
          {...props}
          type="button"
          variant="ghost"
          size="icon-sm"
          class="shrink-0 text-muted-foreground opacity-100 group-hover:opacity-100 sm:opacity-0 sm:focus-visible:opacity-100 sm:data-[state=open]:opacity-100"
          aria-label={t('projekte.bausteine.types.questionMenu', { label: question.label || index + 1 })}
        >
          <Ellipsis />
        </Button>
      {/snippet}
    </DropdownMenu.Trigger>
    <DropdownMenu.Content align="end" class="w-56">
      <DropdownMenu.Item onSelect={editHelp}><Info />{t('projekte.bausteine.types.help')}</DropdownMenu.Item>
      <DropdownMenu.Item disabled={index === 0} onSelect={() => onmove(-1)}><ArrowUp />{t('projekte.bausteine.types.up')}</DropdownMenu.Item>
      <DropdownMenu.Item disabled={index === count - 1} onSelect={() => onmove(1)}><ArrowDown />{t('projekte.bausteine.types.down')}</DropdownMenu.Item>
      {#if others.length}
        <DropdownMenu.Separator />
        <DropdownMenu.Label class="text-xs text-muted-foreground">{t('projekte.bausteine.types.moveTo')}</DropdownMenu.Label>
        {#each others as other (other.section.id)}
          <DropdownMenu.Item onSelect={() => onsection(other.section.id)}><FolderInput />{other.label}</DropdownMenu.Item>
        {/each}
      {/if}
      <DropdownMenu.Separator />
      <DropdownMenu.Item variant="destructive" onSelect={onremove}><Trash2 />{t('projekte.bausteine.types.removeQuestion')}</DropdownMenu.Item>
    </DropdownMenu.Content>
  </DropdownMenu.Root>
</li>
