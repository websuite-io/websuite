<script lang="ts">
  /**
   * Der Blockeditor des Core (`docs/roadmap/v1-3-2/blockeditor.md`).
   *
   * Jeder Textblock ist ein `<textarea>`, das mit dem Inhalt wächst - IME, Rechtschreibung, Handy und
   * Vorleseanwendungen liefert der Browser. Formatiert wird mit der kurzen Schreibweise (`inline.ts`); im
   * Dokument stehen Abschnitte mit Marken, nie HTML. Gespeichert wird vom einbindenden Modul (`bind:doc`), der
   * Server prüft mit `blockdoc.validate`.
   *
   * Eingefügtes HTML und mehrzeiliges Markdown werden Blöcke (`paste.ts`, `markdown.ts`), nie DOM.
   * Blöcke kommen über `/`, aus der Palette (`BlockPalette`: ziehen oder `insert()`) oder als hineingezogene
   * Dateien (Medienblöcke, nur mit `media`).
   *
   * Tasten: Enter teilt, Backspace am Anfang verbindet, Pfeile am Rand wechseln den Block, `/` in einem leeren
   * Block öffnet das Menü, Alt + Pfeil verschiebt, ⌘Z/Strg+Z und ⇧⌘Z/Strg+Y gehen durch den eigenen Verlauf.
   */
  import { tick } from 'svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { safeHref } from '#core/design/safeHref.ts';
  import { dropIndex, keyIndex } from '#core/design/reorder.ts';
  import Hint from '#design/Hint.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { Checkbox } from '#design/ui/checkbox/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { icon } from '#core/shell/icons.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { ArrowDown, ArrowUp, GripVertical, Plus, Trash2 } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import BlockView from './BlockView.svelte';
  import MediaBlock from './MediaBlock.svelte';
  import Spans from './Spans.svelte';
  import { DRAG_TYPE, MEDIA_TYPES, blockForFile, blockKey, createBlock, hasText, matchBlocks, offeredBlocks, type RegisteredBlock } from './blocks.ts';
  import { History, type Caret } from './history.ts';
  import { shorthandOffset, toShorthand, toSpans } from './inline.ts';
  import type { MediaAdapter } from './media.ts';
  import { changeType, indexOf, insertAfter, insertAt, listNumber, mergeBackward, move, pasteBlocks, remove, split, update } from './ops.ts';
  import { fromMarkdown } from './markdown.ts';
  import { htmlToBlocks } from './paste.ts';
  import { LIMITS, newBlock, readonlyVersion, spansText, upgrade, type Block, type BlockDoc } from './schema.ts';

  interface Props {
    doc: BlockDoc;
    /** Welche Arten das `/`-Menü anbietet; ohne Angabe alle. */
    blocks?: string[];
    media?: MediaAdapter;
    readonly?: boolean;
    /** Für Vorleseanwendungen - etwa „Inhalt der Lektion“. */
    label?: string;
  }

  let { doc = $bindable(), blocks: allowed, media, readonly = false, label = '' }: Props = $props();

  const heading = ['', 'text-2xl font-bold tracking-tight', 'text-lg font-semibold tracking-tight', 'text-sm font-semibold'];

  const registry = $derived(modules.blocks);
  const known = $derived(new Map(registry.map((block) => [block.type, block])));
  const offer = $derived(offeredBlocks(registry, allowed, Boolean(media)));
  const locked = $derived(readonly || readonlyVersion(doc));

  const history = new History();
  let root = $state<HTMLElement | null>(null);
  let focused = $state<string | null>(null);
  let draft = $state('');
  let announcement = $state('');
  let menu = $state<{ id: string; query: string; active: number } | null>(null);
  let dragFrom = $state<number | null>(null);
  let dropAt = $state<{ index: number; after: boolean } | null>(null);
  /** Der Block, in dem zuletzt der Fokus stand - dort fügt ein Klick in der Palette ein. */
  let lastFocused = $state<string | null>(null);
  /** Laufende Uploads je Block. */
  let uploading = $state<Record<string, number>>({});

  const choices = $derived(menu ? matchBlocks(offer, menu.query, t) : []);

  $effect.pre(() => {
    if (!doc || !Array.isArray(doc.content)) doc = upgrade(doc);
  });

  const textual = (type: string) => hasText(registry, type);

  function caret(): Caret {
    const area = focused ? fieldOf(focused) : null;
    return focused ? { id: focused, offset: area?.selectionStart ?? 0, draft } : null;
  }

  function fieldOf(id: string): HTMLTextAreaElement | null {
    return root?.querySelector<HTMLTextAreaElement>(`[data-block="${CSS.escape(id)}"] textarea[data-text]`) ?? null;
  }

  function commit(next: BlockDoc, key: string | null = null) {
    if (next === doc) return;
    history.record($state.snapshot(doc) as BlockDoc, caret(), key);
    doc = next;
  }

  async function focusBlock(id: string, offset: number | 'end' = 0) {
    await tick();
    const area = fieldOf(id);
    if (area) {
      area.focus();
      const at = offset === 'end' ? area.value.length : Math.min(offset, area.value.length);
      area.setSelectionRange(at, at);
    } else {
      root?.querySelector<HTMLElement>(`[data-block="${CSS.escape(id)}"] [data-focus]`)?.focus();
    }
  }

  /** Das Feld wächst mit dem Inhalt; neu gemessen, wenn sich Text oder Vorschau ändern. */
  function grow(node: HTMLTextAreaElement, _key?: unknown) {
    const fit = () => {
      node.style.height = 'auto';
      node.style.height = `${node.scrollHeight}px`;
    };
    fit();
    return { update: fit };
  }

  /** Ohne Fokus zeigt ein Block mit Auszeichnung die Vorschau statt der kurzen Schreibweise. */
  function previewing(block: Block): boolean {
    return focused !== block.id && toShorthand(block.text) !== spansText(block.text);
  }

  /** Klick in die Vorschau: dieselbe Stelle in der kurzen Schreibweise, Links folgen nicht. */
  async function openPreview(event: MouseEvent, block: Block) {
    event.preventDefault();
    const box = event.currentTarget as HTMLElement;
    let offset = spansText(block.text).length;
    const withCaret = document as Document & { caretPositionFromPoint?: (x: number, y: number) => { offsetNode: Node; offset: number } | null };
    const point = withCaret.caretPositionFromPoint?.(event.clientX, event.clientY);
    const range = point ? null : document.caretRangeFromPoint?.(event.clientX, event.clientY);
    const node = point?.offsetNode ?? range?.startContainer;
    if (node && box.contains(node)) {
      const before = document.createRange();
      before.setStart(box, 0);
      before.setEnd(node, point?.offset ?? range?.startOffset ?? 0);
      offset = before.toString().length;
    }
    focused = block.id;
    draft = toShorthand(block.text);
    await focusBlock(block.id, shorthandOffset(block.text, offset));
  }

  function onfocus(block: Block) {
    if (focused !== block.id) {
      focused = block.id;
      draft = toShorthand(block.text);
    }
  }

  function onblur(block: Block) {
    if (focused === block.id) focused = null;
    if (menu?.id === block.id) menu = null;
  }

  function oninput(block: Block, value: string) {
    draft = value.length > LIMITS.chars ? value.slice(0, LIMITS.chars) : value;
    commit(update(doc, block.id, { text: toSpans(draft) }), block.id);
    const slash = /^\/(\S*)$/.exec(draft);
    menu = slash ? { id: block.id, query: slash[1], active: 0 } : null;
  }

  async function choose(block: Block, choice: RegisteredBlock) {
    menu = null;
    const attrs = choice.create?.();
    let next = changeType(update(doc, block.id, { text: [] }), block.id, choice.type, attrs, Boolean(choice.text));
    draft = '';
    if (!choice.text) {
      const after = newBlock('paragraph');
      next = insertAfter(next, block.id, after);
      commit(next);
      if (choice.type === 'divider') return focusBlock(after.id);
      return focusBlock(block.id);
    }
    commit(next);
    return focusBlock(block.id);
  }

  function announce(index: number) {
    announcement = t('editor.moved', { n: index + 1, count: doc.content.length });
  }

  async function moveBlock(from: number, to: number) {
    if (to < 0 || to >= doc.content.length || from === to) return;
    const id = doc.content[from].id;
    const offset = fieldOf(id)?.selectionStart ?? 0;
    commit(move(doc, from, to));
    announce(to);
    await focusBlock(id, offset);
  }

  async function removeBlock(index: number) {
    const block = doc.content[index];
    const neighbour = doc.content[index - 1] ?? doc.content[index + 1];
    commit(remove(doc, block.id));
    if (neighbour) await focusBlock(neighbour.id, 'end');
  }

  async function addAtEnd() {
    const last = doc.content.at(-1);
    if (last && textual(last.type) && !last.text?.length) return focusBlock(last.id);
    const block = newBlock('paragraph');
    commit(insertAfter(doc, null, block));
    await focusBlock(block.id);
  }

  async function restore(step: { doc: BlockDoc; caret: Caret } | null) {
    if (!step) return;
    doc = step.doc;
    menu = null;
    if (step.caret && indexOf(doc, step.caret.id) >= 0) {
      focused = step.caret.id;
      draft = step.caret.draft ?? toShorthand(doc.content[indexOf(doc, step.caret.id)].text);
      await focusBlock(step.caret.id, step.caret.offset);
    }
  }

  function historyKey(event: KeyboardEvent): boolean {
    const mod = event.metaKey || event.ctrlKey;
    if (!mod) return false;
    const key = event.key.toLowerCase();
    if (key === 'z' && !event.shiftKey) {
      event.preventDefault();
      void restore(history.undo($state.snapshot(doc) as BlockDoc, caret()));
      return true;
    }
    if ((key === 'z' && event.shiftKey) || key === 'y') {
      event.preventDefault();
      void restore(history.redo($state.snapshot(doc) as BlockDoc, caret()));
      return true;
    }
    return false;
  }

  function moveKey(event: KeyboardEvent, index: number): boolean {
    if (!event.altKey) return false;
    const to = keyIndex(event.key, index, doc.content.length);
    if (to === null) return false;
    event.preventDefault();
    void moveBlock(index, to);
    return true;
  }

  async function onkeydown(event: KeyboardEvent, block: Block, index: number) {
    if (historyKey(event) || moveKey(event, index)) return;
    const area = event.currentTarget as HTMLTextAreaElement;
    if (menu?.id === block.id) {
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const step = event.key === 'ArrowDown' ? 1 : -1;
        menu.active = (menu.active + step + Math.max(choices.length, 1)) % Math.max(choices.length, 1);
        return;
      }
      if (event.key === 'Enter' && choices[menu.active]) {
        event.preventDefault();
        await choose(block, choices[menu.active]);
        return;
      }
      if (event.key === 'Escape') {
        event.preventDefault();
        menu = null;
        return;
      }
    }
    const start = area.selectionStart;
    const end = area.selectionEnd;
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      const value = area.value;
      const result = split(doc, block.id, toSpans(value.slice(0, start)), toSpans(value.slice(end)));
      commit(result.doc);
      focused = null;
      await focusBlock(result.focus);
      return;
    }
    if (event.key === 'Backspace' && start === 0 && end === 0) {
      if (block.type !== 'paragraph' && known.get(block.type)?.module === 'core') {
        event.preventDefault();
        commit(changeType(doc, block.id, 'paragraph'));
        return;
      }
      const result = mergeBackward(doc, block.id, textual);
      if (result) {
        event.preventDefault();
        commit(result.doc);
        focused = null;
        await focusBlock(result.focus, result.offset);
      }
      return;
    }
    if (event.key === 'ArrowUp' && start === 0 && end === 0 && index > 0) {
      event.preventDefault();
      await focusBlock(doc.content[index - 1].id, 'end');
      return;
    }
    if (event.key === 'ArrowDown' && start === area.value.length && index < doc.content.length - 1) {
      event.preventDefault();
      await focusBlock(doc.content[index + 1].id, 0);
    }
  }

  /**
   * Einfügen: Dateien (mit `media`) werden Medienblöcke; HTML (aus Browser, Docs, Word) über `htmlToBlocks`, mehrzeiliger Text als Markdown. Ein einzelner
   * Absatz kommt an den Cursor (mit Marken in kurzer Schreibweise), mehrere Blöcke teilen den Block. Arten, die
   * dieser Editor nicht anbietet, werden Absätze; Blöcke ohne Text fallen dann weg. Einzeiliger reiner Text
   * bleibt beim Browser.
   */
  async function onpaste(event: ClipboardEvent, block: Block) {
    const data = event.clipboardData;
    if (!data) return;
    if (media && data.files.length) {
      // Bildschirmfoto oder Datei aus der Zwischenablage: Medienblock dahinter, hochladen.
      event.preventDefault();
      return dropFiles([...data.files], indexOf(doc, block.id) + 1);
    }
    const html = data.getData('text/html');
    const plain = data.getData('text/plain');
    let pasted: Block[] = [];
    if (html) pasted = htmlToBlocks(new DOMParser().parseFromString(html, 'text/html').body);
    else if (plain.includes('\n')) pasted = fromMarkdown(plain).content;
    else return;
    pasted = pasted.flatMap((item) => {
      if (offer.some((def) => def.type === item.type)) return [item];
      return item.text?.length ? [{ ...item, type: 'paragraph', attrs: undefined }] : [];
    });
    event.preventDefault();
    const area = event.currentTarget as HTMLTextAreaElement;
    const before = area.value.slice(0, area.selectionStart);
    const after = area.value.slice(area.selectionEnd);
    if (!pasted.length) return;
    if (pasted.length === 1 && pasted[0].type === 'paragraph') {
      const insert = toShorthand(pasted[0].text);
      const value = (before + insert + after).slice(0, LIMITS.chars);
      oninput(block, value);
      await tick();
      const at = Math.min(before.length + insert.length, value.length);
      area.setSelectionRange(at, at);
      return;
    }
    const result = pasteBlocks(doc, block.id, toSpans(before), pasted, toSpans(after), textual);
    commit(result.doc);
    focused = null;
    await focusBlock(result.focus, result.offset);
  }

  /** Tasten auf einem Block ohne Text (Trennlinie, Bild, Platzhalter). */
  async function onboxkey(event: KeyboardEvent, block: Block, index: number) {
    if (historyKey(event) || moveKey(event, index)) return;
    if (event.key === 'Backspace' || event.key === 'Delete') {
      event.preventDefault();
      await removeBlock(index);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      const next = newBlock('paragraph');
      commit(insertAfter(doc, block.id, next));
      await focusBlock(next.id);
    } else if (event.key === 'ArrowUp' && index > 0) {
      event.preventDefault();
      await focusBlock(doc.content[index - 1].id, 'end');
    } else if (event.key === 'ArrowDown' && index < doc.content.length - 1) {
      event.preventDefault();
      await focusBlock(doc.content[index + 1].id, 0);
    }
  }

  /** Was gerade gezogen wird: ein Block des Dokuments, einer aus der Palette oder Dateien. */
  function dragKind(event: DragEvent): 'move' | 'block' | 'files' | null {
    if (dragFrom !== null) return 'move';
    const types = event.dataTransfer?.types ?? [];
    if (types.includes(DRAG_TYPE)) return 'block';
    if (media && types.includes('Files')) return 'files';
    return null;
  }

  function ondragover(event: DragEvent, index: number) {
    const kind = dragKind(event);
    if (!kind) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.dataTransfer) event.dataTransfer.dropEffect = kind === 'move' ? 'move' : 'copy';
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    dropAt = { index, after: event.clientY > box.top + box.height / 2 };
  }

  /** Über dem Rest der Fläche (Lücken, „Block hinzufügen“): ans Ende. */
  function ondragoverEnd(event: DragEvent) {
    const kind = dragKind(event);
    if (!kind) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = kind === 'move' ? 'move' : 'copy';
    dropAt = doc.content.length ? { index: doc.content.length - 1, after: true } : { index: -1, after: true };
  }

  function ondragleave(event: DragEvent) {
    if (!root?.contains(event.relatedTarget as Node | null)) dropAt = null;
  }

  function ondrop(event: DragEvent) {
    const kind = dragKind(event);
    if (!kind) return;
    event.preventDefault();
    event.stopPropagation();
    const target = dropAt ? dropAt.index + (dropAt.after ? 1 : 0) : doc.content.length;
    if (kind === 'move' && dragFrom !== null && dropAt && dropAt.index >= 0) {
      const to = dropIndex(dragFrom, dropAt.index, dropAt.after);
      if (to !== null) void moveBlock(dragFrom, to);
    } else if (kind === 'block') {
      const def = offer.find((block) => blockKey(block) === event.dataTransfer?.getData(DRAG_TYPE));
      if (def) void insertBlock(def, target);
    } else if (kind === 'files') {
      void dropFiles([...(event.dataTransfer?.files ?? [])], target);
    }
    dragFrom = null;
    dropAt = null;
  }

  async function insertBlock(def: RegisteredBlock, index: number) {
    const block = createBlock(def);
    const next = insertAt(doc, index, [block]);
    if (next === doc) return;
    commit(next);
    announce(indexOf(doc, block.id));
    await focusBlock(block.id);
  }

  /**
   * Aus der Palette (Klick): in einen leeren Absatz, in dem der Cursor stand, sonst dahinter, sonst ans Ende.
   * Für `bind:this` - `editor.insert(block)`.
   */
  export async function insert(def: RegisteredBlock) {
    if (!offer.some((block) => blockKey(block) === blockKey(def))) return;
    const at = lastFocused ? indexOf(doc, lastFocused) : -1;
    const current = at >= 0 ? doc.content[at] : undefined;
    if (current?.type === 'paragraph' && !current.text?.length) return choose(current, def);
    return insertBlock(def, at >= 0 ? at + 1 : doc.content.length);
  }

  /** Dateien hineingezogen: je Datei ein passender Medienblock, dann hochladen. */
  async function dropFiles(files: File[], index: number) {
    const blocks = files.flatMap((file) => {
      const def = blockForFile(offer, file.type);
      return def ? [{ file, block: createBlock(def) }] : [];
    });
    if (!blocks.length) return;
    commit(insertAt(doc, index, blocks.map((item) => item.block)));
    await Promise.all(blocks.filter((item) => indexOf(doc, item.block.id) >= 0).map((item) => upload(item.block.id, item.file)));
  }

  /** Eine Datei in die Ablage des Moduls; die Kennung kommt in `attrs[key]`. Fehler als Toast. */
  async function upload(id: string, file: File, key = 'media') {
    if (!media) return;
    uploading[id] = (uploading[id] ?? 0) + 1;
    try {
      const stored = await media.upload(file);
      const block = doc.content[indexOf(doc, id)];
      if (!block) return;
      const attrs: Record<string, unknown> = { ...(block.attrs ?? {}), [key]: stored.id };
      if (key === 'media' && 'name' in attrs) attrs.name = file.name.slice(0, LIMITS.alt);
      commit(update(doc, id, { attrs }));
    } catch (error) {
      // Die Meldung des Servers (zu groß, kein Recht) als Beschreibung - sie enthält keine Interna.
      toast.error(t('editor.uploadFailed', { name: file.name }), { description: error instanceof Error ? error.message : undefined });
    } finally {
      uploading[id] -= 1;
      if (!uploading[id]) delete uploading[id];
    }
  }

  function textClass(block: Block): string {
    if (block.type === 'heading') return heading[Math.min(3, Math.max(1, Number(block.attrs?.level) || 2))];
    if (block.type === 'quote') return block.attrs?.variant === 'quote' || !block.attrs?.variant ? 'text-muted-foreground' : '';
    if (block.type === 'todo' && block.attrs?.checked) return 'text-muted-foreground line-through';
    return 'text-sm';
  }
</script>

{#if locked}
  {#if readonlyVersion(doc)}
    <p class="mb-3 text-xs text-muted-foreground">{t('editor.readonlyVersion')}</p>
  {/if}
  <BlockView {doc} {media} />
{:else}
  <div
    bind:this={root}
    class="space-y-0.5"
    role="list"
    aria-label={label || undefined}
    data-block-editor
    ondragover={ondragoverEnd}
    {ondragleave}
    {ondrop}
  >
    {#each doc.content as block, index (block.id)}
      {@const def = known.get(block.type)}
      {@const attrs = block.attrs ?? {}}
      <div
        class="group/block relative flex items-start gap-1 rounded-md {dropAt?.index === index ? (dropAt.after ? 'shadow-[0_2px_0_0_var(--color-primary)]' : 'shadow-[0_-2px_0_0_var(--color-primary)]') : ''} {dragFrom === index ? 'opacity-50' : ''}"
        data-block={block.id}
        role="listitem"
        draggable={dragFrom === index}
        ondragover={(event) => ondragover(event, index)}
        {ondrop}
        ondragend={() => ((dragFrom = null), (dropAt = null))}
        onfocusin={() => (lastFocused = block.id)}
      >
        <div class="flex shrink-0 items-center opacity-0 transition-opacity group-focus-within/block:opacity-100 group-hover/block:opacity-100 [@media(hover:none)]:opacity-100">
          <Hint text={t('editor.handle', { n: index + 1 })}>
            <Button
              variant="ghost"
              size="icon-xs"
              class="cursor-grab max-sm:hidden"
              aria-label={t('editor.handle', { n: index + 1 })}
              onpointerdown={() => (dragFrom = index)}
              onpointerup={() => dropAt === null && (dragFrom = null)}
              ondragstart={(event: DragEvent) => event.dataTransfer?.setData('text/plain', block.id)}
              onkeydown={(event: KeyboardEvent) => moveKey(event, index)}
            >
              <GripVertical />
            </Button>
          </Hint>
          <span class="flex sm:hidden">
            <Button variant="ghost" size="icon-xs" aria-label={t('editor.moveUp')} disabled={index === 0} onclick={() => moveBlock(index, index - 1)}><ArrowUp /></Button>
            <Button variant="ghost" size="icon-xs" aria-label={t('editor.moveDown')} disabled={index === doc.content.length - 1} onclick={() => moveBlock(index, index + 1)}><ArrowDown /></Button>
          </span>
        </div>

        <div class="relative min-w-0 flex-1">
          {#if def?.text && def.module === 'core'}
            <div class="flex items-start gap-2 {block.type === 'quote' ? (attrs.variant === 'quote' || !attrs.variant ? 'border-l-2 pl-3' : 'rounded-md border bg-muted/40 px-3 py-1') : ''}">
              {#if block.type === 'bullet' || block.type === 'numbered'}
                <span class="w-5 shrink-0 pt-1 text-right text-sm text-muted-foreground" aria-hidden="true">{block.type === 'bullet' ? '•' : `${listNumber(doc, index)}.`}</span>
              {:else if block.type === 'todo'}
                <Checkbox
                  class="mt-1.5"
                  checked={Boolean(attrs.checked)}
                  aria-label={t('editor.checked')}
                  onCheckedChange={(checked: boolean) => commit(update(doc, block.id, { attrs: { ...attrs, checked } }))}
                />
              {/if}
              {#if previewing(block)}
                <!-- Nur zum Ansehen und Hineinklicken; gelesen und bearbeitet wird das Feld darunter. -->
                <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
                <div data-preview aria-hidden="true" class="min-w-0 flex-1 cursor-text py-1 leading-relaxed break-words whitespace-pre-wrap {textClass(block)}" onclick={(event) => openPreview(event, block)}><Spans spans={block.text} links={false} /></div>
              {/if}
              <textarea
                data-text
                rows="1"
                class="block w-full resize-none overflow-hidden bg-transparent py-1 leading-relaxed outline-none placeholder:text-muted-foreground/70 {textClass(block)} {previewing(block) ? 'sr-only' : ''}"
                placeholder={focused === block.id ? t('editor.placeholder') : ''}
                aria-label={t(def.title)}
                aria-expanded={menu?.id === block.id}
                aria-controls={menu?.id === block.id ? `menu-${block.id}` : undefined}
                aria-activedescendant={menu?.id === block.id && choices[menu.active] ? `menu-${block.id}-${menu.active}` : undefined}
                role={menu?.id === block.id ? 'combobox' : undefined}
                maxlength={LIMITS.chars}
                value={focused === block.id ? draft : toShorthand(block.text)}
                use:grow={[previewing(block), focused === block.id ? draft : toShorthand(block.text)]}
                onfocus={() => onfocus(block)}
                onblur={() => onblur(block)}
                oninput={(event) => oninput(block, event.currentTarget.value)}
                onkeydown={(event) => onkeydown(event, block, index)}
                onpaste={(event) => onpaste(event, block)}
              ></textarea>
            </div>
            {#if block.type === 'button'}
              <Input
                class="mt-1 h-8 text-xs"
                placeholder="https://…"
                aria-label={t('editor.buttonHref')}
                aria-invalid={Boolean(attrs.href) && !safeHref(attrs.href as string)}
                value={(attrs.href as string) ?? ''}
                oninput={(event: Event) => commit(update(doc, block.id, { attrs: { href: (event.currentTarget as HTMLInputElement).value || null } }), `${block.id}:href`)}
              />
            {/if}
          {:else if block.type === 'divider'}
            <!-- Ein Block ohne Text nimmt den Fokus, damit Tasten (löschen, verschieben, weiter) ihn erreichen. -->
            <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
            <div data-focus tabindex="0" role="separator" aria-label={t('editor.block.divider')} class="rounded py-3 outline-none focus-visible:ring-2 focus-visible:ring-ring" onkeydown={(event) => onboxkey(event, block, index)}>
              <hr />
            </div>
          {:else if media && def?.module === 'core' && MEDIA_TYPES.includes(block.type)}
            <MediaBlock
              {block}
              {def}
              {media}
              uploading={Boolean(uploading[block.id])}
              onfile={(file, key) => upload(block.id, file, key)}
              onattrs={(attrs) => commit(update(doc, block.id, { attrs }), `${block.id}:attrs`)}
              onboxkey={(event) => onboxkey(event, block, index)}
            />
          {:else if def?.edit}
            {#await def.edit() then loaded}
              <loaded.default {block} readonly={false} onchange={(patch) => commit(update(doc, block.id, patch), block.id)} />
            {/await}
          {:else}
            {@const Icon = icon(def?.icon)}
            <!-- Ein Block ohne Text nimmt den Fokus, damit Tasten (löschen, verschieben, weiter) ihn erreichen. -->
            <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
            <div data-focus tabindex="0" role="note" class="flex items-center gap-2 rounded-md border border-dashed bg-card p-3 text-xs text-muted-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring" onkeydown={(event) => onboxkey(event, block, index)}>
              <Icon class="size-4" />
              {def ? t(def.title) : t('editor.unknown')}
            </div>
          {/if}

          {#if menu?.id === block.id}
            <div
              id="menu-{block.id}"
              role="listbox"
              aria-label={t('editor.menu')}
              class="absolute top-full left-0 z-50 mt-1 max-h-72 w-64 overflow-y-auto rounded-lg border bg-popover/75 p-1 text-sm text-popover-foreground shadow-md backdrop-blur-xl backdrop-saturate-150"
            >
              {#each choices as choice, i (choice.title)}
                {@const Icon = icon(choice.icon)}
                <div
                  id="menu-{block.id}-{i}"
                  role="option"
                  tabindex="-1"
                  aria-selected={i === menu.active}
                  class="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 {i === menu.active ? 'bg-accent text-accent-foreground' : ''}"
                  onpointerdown={(event) => (event.preventDefault(), choose(block, choice))}
                  onpointerenter={() => menu && (menu.active = i)}
                >
                  <Icon class="size-4 text-muted-foreground" />{t(choice.title)}
                </div>
              {:else}
                <p class="px-2 py-1.5 text-muted-foreground">{t('editor.menuEmpty')}</p>
              {/each}
            </div>
          {/if}
        </div>

        <div class="shrink-0 opacity-0 transition-opacity group-focus-within/block:opacity-100 group-hover/block:opacity-100 [@media(hover:none)]:opacity-100">
          <Hint text={t('editor.delete')}>
            <Button variant="ghost" size="icon-xs" aria-label={t('editor.delete')} onclick={() => removeBlock(index)}><Trash2 /></Button>
          </Hint>
        </div>
      </div>
    {/each}

    <Button
      variant="ghost"
      size="sm"
      class="text-muted-foreground {dropAt?.index === -1 ? 'ring-2 ring-primary' : ''}"
      onclick={addAtEnd}
      disabled={doc.content.length >= LIMITS.blocks}
    >
      <Plus />{t('editor.add')}
    </Button>
    <div class="sr-only" aria-live="polite">{announcement}</div>
  </div>
{/if}
