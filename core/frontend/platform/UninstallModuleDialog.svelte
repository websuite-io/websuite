<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Field, FieldDescription, FieldLabel } from '#core/design/ui/field/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { TriangleAlert } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Ein Modul deinstallieren - mit der Wahl, ob seine Tabellen mitgehen.
   *
   * Ohne Häkchen bleiben die Daten in der Datenbank: wer das Modul später wieder
   * installiert, findet sie vor. Mit Häkchen sind sie weg, und das verlangt den
   * getippten Namen des Moduls - wie „Alle Daten ersetzen“ in der Sicherung
   * (`ReplaceDataDialog.svelte`). Der Server prüft den Namen noch einmal.
   */
  interface Props {
    open: boolean;
    name: string;
    label: string;
    busy?: boolean;
    onconfirm: (options: { dropTables: boolean; confirm: string }) => void;
    oncancel: () => void;
  }

  let { open, name, label, busy = false, onconfirm, oncancel }: Props = $props();

  let dropTables = $state(false);
  let typed = $state('');
  let dialog = $state<HTMLDialogElement | null>(null);

  let ready = $derived(!dropTables || typed === name);

  $effect(() => {
    if (!dialog) return;
    if (open && !dialog.open) {
      dropTables = false;
      typed = '';
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  });

  function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!ready || busy) return;
    onconfirm({ dropTables, confirm: typed });
  }
</script>

<dialog
  bind:this={dialog}
  class="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-lg border bg-card p-6 text-card-foreground shadow-lg"
  oncancel={(event) => {
    event.preventDefault();
    if (!busy) oncancel();
  }}
>
  <form class="space-y-5" onsubmit={submit}>
    <div class="flex gap-3">
      <TriangleAlert class="mt-0.5 size-5 shrink-0 text-destructive" />
      <div class="space-y-1">
        <h2 class="text-lg font-semibold tracking-tight">{t('modules.uninstall.title', { name: label })}</h2>
        <p class="text-sm text-muted-foreground">{t('modules.uninstall.text')}</p>
      </div>
    </div>

    <div class="flex items-start gap-3 rounded-md border p-3">
      <Checkbox id="drop-tables" bind:checked={dropTables} disabled={busy} class="mt-0.5" />
      <div class="space-y-1">
        <Label for="drop-tables">{t('modules.uninstall.dropTables')}</Label>
        <p class="text-xs text-muted-foreground">{t('modules.uninstall.dropTablesHint')}</p>
      </div>
    </div>

    {#if dropTables}
      <Field>
        {#snippet children()}
          <FieldLabel for="uninstall-confirm">
            {#snippet children()}{t('modules.uninstall.confirmBefore')} <code class="font-mono">{name}</code>{t('modules.uninstall.confirmAfter')}{/snippet}
          </FieldLabel>
          <Input id="uninstall-confirm" bind:value={typed} autocomplete="off" disabled={busy} />
          <FieldDescription>
            {#snippet children()}{t('modules.uninstall.irreversible')}{/snippet}
          </FieldDescription>
        {/snippet}
      </Field>
    {/if}

    <div class="flex justify-end gap-2">
      <Button type="button" variant="outline" onclick={oncancel} disabled={busy}>{t('common.cancel')}</Button>
      <Button type="submit" variant="destructive" disabled={!ready || busy}>
        {dropTables ? t('modules.uninstall.submitDrop') : t('modules.uninstall.submit')}
      </Button>
    </div>
  </form>
</dialog>
