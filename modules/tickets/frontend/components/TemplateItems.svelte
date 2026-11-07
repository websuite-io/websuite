<script lang="ts">
  import { Plus, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { TicketTemplate } from '../lib/api';

  /**
   * Die Zeilen der Textbausteine zum Bearbeiten - Name, Kürzel, Text und (Ticket 0.7) der Text auf
   * Englisch. Für die Bausteine des Unternehmens (`TemplateSettings`) und die eigenen (`PersonalTemplates`).
   */
  let { items = $bindable() }: { items: TicketTemplate[] } = $props();
</script>

<div class="space-y-4">
  {#if !items.length}
    <p class="text-sm text-muted-foreground">{t('tickets.templates.none')}</p>
  {/if}
  {#each items as item, index (item.id || index)}
    <div class="space-y-2 rounded-md border bg-muted/40 p-3">
      <div class="grid grid-cols-[minmax(0,1fr)_5.5rem_auto] items-center gap-2 sm:grid-cols-[minmax(0,1fr)_8rem_auto]">
        <Input bind:value={item.name} placeholder={t('tickets.templates.name')} aria-label={t('tickets.templates.name')} class="h-9" />
        <Input bind:value={item.shortcut} placeholder={t('tickets.templates.shortcut')} aria-label={t('tickets.templates.shortcut')} class="h-9 font-mono" />
        <Hint text={t('tickets.templates.remove')}>
          <Button variant="ghost" size="icon" aria-label={t('tickets.templates.remove')} onclick={() => (items = items.filter((_, i) => i !== index))}><Trash2 size={16} /></Button>
        </Hint>
      </div>
      <Textarea rows={4} bind:value={item.body} aria-label={t('tickets.templates.body')} placeholder={t('tickets.templates.bodyPlaceholder')} />
      <Textarea rows={2} bind:value={item.body_en} aria-label={t('tickets.templates.bodyEn')} placeholder={t('tickets.templates.bodyEnPlaceholder')} />
    </div>
  {/each}
  <div class="flex flex-wrap items-center gap-2">
    <Button variant="outline" size="sm" onclick={() => (items = [...items, { id: '', name: '', shortcut: '', body: '', body_en: '' }])}>
      <Plus size={16} class="mr-1" />{t('tickets.templates.add')}
    </Button>
    <span class="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
      {t('tickets.templates.placeholders')}<InfoHint text={t('tickets.templates.placeholdersHint')} />
    </span>
  </div>
</div>
