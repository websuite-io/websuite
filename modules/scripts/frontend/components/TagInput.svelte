<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { X } from '@lucide/svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { addTag, removeTag, MAX_TAGS, MAX_TAG_LENGTH } from '#modules/scripts/frontend/lib/tags.ts';

  interface Props {
    tags: string[];
    disabled?: boolean;
    onchange: (tags: string[]) => void;
  }

  let { tags, disabled = false, onchange }: Props = $props();
  let draft = $state('');

  function commit() {
    const next = addTag(tags, draft);
    draft = '';
    if (next !== tags) onchange(next);
  }

  function onKeydown(event: KeyboardEvent) {
    if (event.key === 'Enter' || event.key === ',') {
      event.preventDefault();
      commit();
      return;
    }
    // Backspace on an empty field removes the last tag - the usual shortcut.
    if (event.key === 'Backspace' && draft === '' && tags.length > 0) {
      onchange(tags.slice(0, -1));
    }
  }
</script>

<div class="space-y-2">
  {#if tags.length > 0}
    <div class="flex flex-wrap gap-1.5">
      {#each tags as tag (tag)}
        <span class="inline-flex items-center gap-1 rounded-full bg-secondary px-2.5 py-1 text-xs">
          {tag}
          <button
            type="button"
            class="text-muted-foreground hover:text-foreground disabled:opacity-50"
            aria-label={t('scripts.c.tags.remove', { tag })}
            {disabled}
            onclick={() => onchange(removeTag(tags, tag))}
          >
            <X size={12} />
          </button>
        </span>
      {/each}
    </div>
  {/if}

  {#if tags.length < MAX_TAGS}
    <Input
      bind:value={draft}
      {disabled}
      maxlength={MAX_TAG_LENGTH}
      placeholder={t('scripts.ui.tagEingebenEnterZumHinzufuegen')}
      onkeydown={onKeydown}
      onblur={commit}
    />
  {:else}
    <p class="text-xs text-muted-foreground">{t('scripts.c.tags.max', { max: MAX_TAGS })}</p>
  {/if}
</div>
