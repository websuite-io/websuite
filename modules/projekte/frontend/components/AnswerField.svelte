<script lang="ts" module>
  /** Was das Feld von einer Datei braucht - die Dateien der Bausteine und des Portals haben mehr. */
  export interface FieldFile {
    id: string;
    name: string;
    size: number;
    content_type: string;
    url: string;
    question_id: string;
  }
</script>

<script lang="ts" generics="F extends FieldFile">
  import { Paperclip, Plus, X } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import FileAttachments from '#core/design/FileAttachments.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { Answer, Question } from '../lib/answers';

  /**
   * Das Feld zu einer Frage beim Ausfüllen: eine Zeile (Text, Link), ein großes Textfeld, das mitwächst
   * (langer Text), eine Auswahl, eine Liste mit beliebig vielen Einträgen (etwa Personas) oder Dateien.
   * Für die Bausteine im Team und im Kunden-Portal (`public/`): `requiredText` sagt, wozu die Pflicht gilt,
   * `canRemove` begrenzt, welche Dateien man entfernen darf (im Portal nur eigene); `disabled` nur lesen.
   */
  interface Props {
    question: Question;
    value: Answer | undefined;
    invalid?: boolean;
    requiredText?: string;
    disabled?: boolean;
    files?: F[];
    canRemove?: (file: F) => boolean;
    onupload?: (files: File[]) => void;
    onremovefile?: (file: F) => void;
  }

  let {
    question, value = $bindable(), invalid = false, requiredText, disabled = false, files = [], canRemove, onupload, onremovefile
  }: Props = $props();

  const fieldId = $derived(`asset-q-${question.id}`);
  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';

  /** Eine Liste hat immer mindestens ein (leeres) Feld - so sieht man, wo man schreibt. */
  let entries = $derived(Array.isArray(value) ? value : value ? [value] : []);
  let shown = $derived(entries.length ? entries : ['']);

  function setEntry(index: number, text: string) {
    const next = [...shown];
    next[index] = text;
    value = next;
  }

  function addEntry() {
    value = [...shown, ''];
    const at = shown.length;
    requestAnimationFrame(() => document.getElementById(`${fieldId}-${at}`)?.focus());
  }

  function removeEntry(index: number) {
    value = shown.filter((_, n) => n !== index);
  }

  function chosen(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const picked = [...(input.files ?? [])];
    if (picked.length) onupload?.(picked);
    input.value = '';
  }

  let text = $derived(typeof value === 'string' ? value : Array.isArray(value) ? value.join('\n') : '');
</script>

<div class="space-y-1.5">
  <Label for={question.kind === 'list' ? `${fieldId}-0` : fieldId} class="flex items-center gap-1">
    {question.label}{#if question.required}<span class="text-destructive" aria-hidden="true">*</span>{/if}
    {#if question.help}<InfoHint text={question.help} />{/if}
  </Label>
  {#if question.kind === 'long'}
    <Textarea id={fieldId} class="min-h-40" value={text} {disabled} oninput={(e) => (value = e.currentTarget.value)} aria-invalid={invalid} />
  {:else if question.kind === 'choice'}
    <select id={fieldId} class={selectClass} value={text} {disabled} onchange={(e) => (value = e.currentTarget.value)} aria-invalid={invalid}>
      <option value="">{t('projekte.answer.choose')}</option>
      {#each question.choices ?? [] as choice (choice)}<option value={choice}>{choice}</option>{/each}
    </select>
  {:else if question.kind === 'list'}
    <ul class="space-y-2">
      {#each shown as entry, index (index)}
        <li class="flex items-start gap-2">
          <Textarea
            id="{fieldId}-{index}"
            class="min-h-9 flex-1"
            rows={1}
            value={entry}
            {disabled}
            aria-label={t('projekte.answer.list.entry', { label: question.label, n: index + 1 })}
            aria-invalid={invalid}
            oninput={(e) => setEntry(index, e.currentTarget.value)}
          />
          {#if !disabled}
            <Hint text={t('projekte.answer.list.remove')}>
              <Button type="button" variant="ghost" size="icon" aria-label={t('projekte.answer.list.remove')} disabled={shown.length === 1 && !entry} onclick={() => removeEntry(index)}><X size={16} /></Button>
            </Hint>
          {/if}
        </li>
      {/each}
    </ul>
    {#if !disabled}<Button type="button" variant="outline" size="sm" onclick={addEntry}><Plus />{t('projekte.answer.list.add')}</Button>{/if}
  {:else if question.kind === 'file'}
    <!-- Entfernbar nur, was `canRemove` erlaubt - getrennt gezeigt, damit `onremove` je Liste gilt. -->
    {@const removable = onremovefile && !disabled ? files.filter((f) => !canRemove || canRemove(f)) : []}
    {@const fixed = files.filter((f) => !removable.includes(f))}
    {#if fixed.length || removable.length}
      <div class="flex flex-wrap gap-2">
        <FileAttachments files={fixed} />
        <FileAttachments files={removable} onremove={(file) => { const found = files.find((f) => f.id === file.id); if (found) onremovefile?.(found); }} />
      </div>
    {:else if disabled}
      <p class="text-sm text-muted-foreground">{t('projekte.answer.files.none')}</p>
    {/if}
    {#if !disabled}
      <input id={fieldId} type="file" multiple class="sr-only" onchange={chosen} />
      <Button type="button" variant="outline" size="sm" aria-invalid={invalid} onclick={() => document.getElementById(fieldId)?.click()}>
        <Paperclip />{t('projekte.answer.files.add')}
      </Button>
    {/if}
  {:else}
    <Input id={fieldId} type={question.kind === 'link' ? 'url' : 'text'} value={text} {disabled} oninput={(e) => (value = e.currentTarget.value)} aria-invalid={invalid} />
  {/if}
  {#if invalid}<p class="text-xs text-destructive">{requiredText ?? t('projekte.answer.required')}</p>{/if}
</div>
