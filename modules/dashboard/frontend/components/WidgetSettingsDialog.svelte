<!--
  Die Einstellungen eines Widgets - gebaut aus seiner Beschreibung
  (`config` der Definition), nicht von Hand je Widget. Dazu immer ein eigener
  Titel, damit zwei gleiche Widgets unterscheidbar sind.
-->
<script lang="ts">
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import { optionsOf, widgetConfig, type RegisteredWidget } from '#core/shell/widgets.ts';
  import type { Placement } from '../lib/layout';
  import { t } from '#core/i18n/i18n.svelte.ts';

  interface Props {
    placement: Placement | null;
    widget: RegisteredWidget | undefined;
    onsave: (config: Record<string, unknown>) => void;
    onclose: () => void;
  }

  let { placement, widget, onsave, onclose }: Props = $props();

  let values = $state<Record<string, unknown>>({});

  $effect(() => {
    if (placement) values = { ...widgetConfig(widget, placement.config) };
  });

  function submit(event: SubmitEvent) {
    event.preventDefault();
    onsave($state.snapshot(values));
  }
</script>

<Dialog.Root open={placement !== null} onOpenChange={(open) => !open && onclose()}>
  <Dialog.Content class="sm:max-w-md">
    <Dialog.Header>
      <Dialog.Title>{t('dashboard.settings.title', { name: widget?.title ? t(widget.title) : 'Widget' })}</Dialog.Title>
      <Dialog.Description>{widget?.description ? t(widget.description) : ''}</Dialog.Description>
    </Dialog.Header>
    <form class="space-y-4" onsubmit={submit}>
      <div class="space-y-1.5">
        <Label for="widget-title">{t('dashboard.settings.name')}</Label>
        <Input
          id="widget-title"
          placeholder={widget?.label?.(values) || (widget?.title && t(widget.title))}
          bind:value={values.title as string}
        />
      </div>
      {#each widget?.config ?? [] as field (field.key)}
        <div class="space-y-1.5">
          {#if field.type === 'boolean'}
            <div class="flex items-center justify-between gap-3">
              <Label for="widget-{field.key}">{t(field.label)}</Label>
              <Switch
                id="widget-{field.key}"
                checked={values[field.key] === true}
                onCheckedChange={(v) => (values[field.key] = v)}
              />
            </div>
          {:else if field.type === 'select'}
            <Label>{t(field.label)}</Label>
            <Select.Root
              type="single"
              value={String(values[field.key] ?? '')}
              onValueChange={(v) => (values[field.key] = v)}
            >
              <Select.Trigger class="w-full">
                {t(optionsOf(field).find((o) => o.value === values[field.key])?.label ?? 'dashboard.settings.choose')}
              </Select.Trigger>
              <Select.Content>
                {#each optionsOf(field) as option (option.value)}
                  <Select.Item value={option.value}>{t(option.label)}</Select.Item>
                {/each}
              </Select.Content>
            </Select.Root>
          {:else if field.type === 'number'}
            <Label for="widget-{field.key}">{t(field.label)}</Label>
            <Input
              id="widget-{field.key}"
              type="number"
              min={field.min}
              max={field.max}
              value={values[field.key] as number}
              oninput={(e) => (values[field.key] = Number((e.currentTarget as HTMLInputElement).value))}
            />
          {:else}
            <Label for="widget-{field.key}">{t(field.label)}</Label>
            <Input
              id="widget-{field.key}"
              placeholder={field.placeholder ? t(field.placeholder) : undefined}
              bind:value={values[field.key] as string}
            />
          {/if}
        </div>
      {/each}
      <Dialog.Footer>
        <Button type="button" variant="outline" onclick={onclose}>{t('common.cancel')}</Button>
        <Button type="submit">{t('dashboard.apply')}</Button>
      </Dialog.Footer>
    </form>
  </Dialog.Content>
</Dialog.Root>
