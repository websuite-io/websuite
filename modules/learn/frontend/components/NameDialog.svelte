<script lang="ts">
  import { untrack } from 'svelte';
  /**
   * Ein Name für etwas Neues oder Umbenanntes (Akademie, Kurs, Modul, Lektion). Mit `choices` zusätzlich eine
   * Auswahl - beim neuen Kurs die Akademie. Fehler des Servers zeigt der Aufrufer als Toast; der Dialog bleibt
   * dann offen.
   */
  import { Button } from '#design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#design/ui/dialog/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import * as Select from '#design/ui/select/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  interface Props {
    title: string;
    label: string;
    confirm: string;
    value?: string;
    choices?: { value: string; label: string }[];
    choiceLabel?: string;
    /** Gibt `false` zurück, wenn es nicht geklappt hat - dann bleibt der Dialog offen. */
    onsubmit: (name: string, choice: string) => Promise<boolean>;
    onclose: () => void;
  }

  let { title, label, confirm, value = '', choices, choiceLabel = '', onsubmit, onclose }: Props = $props();

  // Nur der Anfangswert - danach gehört das Feld dem, der tippt.
  let name = $state(untrack(() => value));
  let choice = $state(untrack(() => choices?.[0]?.value ?? ''));
  let busy = $state(false);
  let open = $state(true);

  $effect(() => {
    if (!open) onclose();
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!name.trim() || busy) return;
    busy = true;
    try {
      if (await onsubmit(name.trim(), choice)) open = false;
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{title}</DialogTitle>
    </DialogHeader>
    <form class="space-y-4" onsubmit={submit}>
      {#if choices?.length}
        <div class="space-y-1.5">
          <Label>{choiceLabel}</Label>
          <Select.Root type="single" value={choice} onValueChange={(v) => (choice = v)}>
            <Select.Trigger class="w-full">{choices.find((c) => c.value === choice)?.label ?? ''}</Select.Trigger>
            <Select.Content>
              {#each choices as option (option.value)}
                <Select.Item value={option.value}>{option.label}</Select.Item>
              {/each}
            </Select.Content>
          </Select.Root>
        </div>
      {/if}
      <div class="space-y-1.5">
        <Label for="learn-name">{label}</Label>
        <!-- svelte-ignore a11y_autofocus -->
        <Input id="learn-name" bind:value={name} maxlength={200} autofocus data-testid="learn-name" />
      </div>
      <DialogFooter>
        <Button type="button" variant="outline" onclick={() => (open = false)}>{t('common.cancel')}</Button>
        <Button type="submit" disabled={!name.trim() || busy}>{confirm}</Button>
      </DialogFooter>
    </form>
  </DialogContent>
</Dialog>
