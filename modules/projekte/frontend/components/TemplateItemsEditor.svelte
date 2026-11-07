<script lang="ts">
  import { ArrowDown, ArrowUp, Plus, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { emptyMilestone, emptyTask, move, removeAt } from '../lib/forms';
  import type { TemplateItem } from '../types';

  /**
   * Die Einträge einer Vorlage bearbeiten (Projekt 0.9): Meilensteine und ihre Aufgaben anlegen, ändern,
   * nach oben/unten schieben, löschen. Termine als Tage ab Beginn des Projekts. Ein Meilenstein ohne
   * Titel steht für Aufgaben ohne Meilenstein. Gespeichert wird mit dem Formular drumherum.
   *
   * Erweiterungen tragen je Meilenstein bei (Platz `projekte.template.milestone`, etwa das Feld „Baustein“) -
   * sie lesen und ändern nur `item.ext[<ihre Kennung>]`. Neben „Meilenstein hinzufügen“ ein Platz für weitere
   * Knöpfe (`projekte.template.items`, etwa „+ Baustein“), die über `onadd` einen fertigen Meilenstein anhängen.
   * `companyId`: das Unternehmen der Vorlage.
   */
  let { items = $bindable(), companyId = '' }: { items: TemplateItem[]; companyId?: string } = $props();

  const iconButton = (label: string) => ({ variant: 'ghost' as const, size: 'icon-sm' as const, 'aria-label': label, type: 'button' as const });
</script>

<div class="space-y-4">
  <h3 class="flex items-center gap-1 text-sm font-medium">{t('projekte.templates.items')}<InfoHint text={t('projekte.templates.itemsHint')} /></h3>
  {#each items as item, index (index)}
    <div class="space-y-4 rounded-md border bg-muted/40 p-3">
      <div class="flex items-end gap-2">
        <div class="min-w-0 flex-1 space-y-1.5">
          <Label for="tpl-m-{index}">{t('projekte.templates.milestone')}</Label>
          <Input id="tpl-m-{index}" bind:value={item.title} placeholder={t('projekte.milestone.none')} />
        </div>
        <div class="w-20 space-y-1.5">
          <Label for="tpl-m-{index}-days">{t('projekte.templates.days')}</Label>
          <Input id="tpl-m-{index}-days" type="number" inputmode="numeric" bind:value={item.offset_days} />
        </div>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <Label for="tpl-m-{index}-portal" class="flex items-center gap-2 text-sm font-normal">
          <Switch id="tpl-m-{index}-portal" checked={item.portal_visible} onCheckedChange={(on) => (item.portal_visible = on)} />
          {t('projekte.templates.portal')}
        </Label>
        <div class="flex gap-1">
          <Hint text={t('projekte.templates.up')}>
            <Button {...iconButton(t('projekte.templates.up'))} disabled={index === 0} onclick={() => (items = move(items, index, -1))}><ArrowUp /></Button>
          </Hint>
          <Hint text={t('projekte.templates.down')}>
            <Button {...iconButton(t('projekte.templates.down'))} disabled={index === items.length - 1} onclick={() => (items = move(items, index, 1))}><ArrowDown /></Button>
          </Hint>
          <Hint text={t('projekte.templates.removeMilestone')}>
            <Button {...iconButton(t('projekte.templates.removeMilestone'))} onclick={() => (items = removeAt(items, index))}><Trash2 /></Button>
          </Hint>
        </div>
      </div>
      {#if item.title}
        <Contributions
          name="projekte.template.milestone"
          props={{ ext: item.ext ?? {}, companyId, index, onchange: (ext: Record<string, unknown>) => (item.ext = ext) }}
        />
      {/if}
      <ul class="space-y-2">
        {#each item.tasks as task, n (n)}
          <li class="flex flex-wrap items-center gap-2 sm:flex-nowrap">
            <Input aria-label={t('projekte.task.field.title')} class="w-full min-w-0 sm:w-auto sm:flex-1" bind:value={task.title} placeholder={t('projekte.templates.taskPlaceholder')} />
            <Input aria-label={t('projekte.templates.days')} class="w-20 sm:w-16" type="number" inputmode="numeric" bind:value={task.offset_days} />
            <div class="ml-auto flex gap-1">
              <Hint text={t('projekte.templates.up')}>
                <Button {...iconButton(t('projekte.templates.up'))} disabled={n === 0} onclick={() => (item.tasks = move(item.tasks, n, -1))}><ArrowUp /></Button>
              </Hint>
              <Hint text={t('projekte.templates.removeTask')}>
                <Button {...iconButton(t('projekte.templates.removeTask'))} onclick={() => (item.tasks = removeAt(item.tasks, n))}><Trash2 /></Button>
              </Hint>
            </div>
          </li>
        {/each}
      </ul>
      <Button type="button" variant="ghost" size="sm" onclick={() => (item.tasks = [...item.tasks, emptyTask()])}><Plus />{t('projekte.templates.addTask')}</Button>
    </div>
  {/each}
  <div class="flex flex-wrap gap-2">
    <Button type="button" variant="outline" size="sm" onclick={() => (items = [...items, emptyMilestone()])}><Plus />{t('projekte.templates.addMilestone')}</Button>
    <Contributions name="projekte.template.items" props={{ companyId, onadd: (item: TemplateItem) => (items = [...items, item]) }} />
  </div>
</div>
