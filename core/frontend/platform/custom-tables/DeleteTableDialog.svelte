<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { CustomTableInfo } from '#core/api/customTables.ts';

  /**
   * Eine eigene Tabelle löschen - mit dem getippten Namen (`t_…`), wie das Deinstallieren eines
   * Moduls samt Tabellen. Der Server prüft den Namen noch einmal und verlangt bei Datensätzen eine
   * frische Anmeldung.
   */
  interface Props {
    table: CustomTableInfo;
    busy?: boolean;
    onconfirm: (confirm: string) => void;
    oncancel: () => void;
  }

  let { table, busy = false, onconfirm, oncancel }: Props = $props();
  let typed = $state('');
</script>

<Dialog open onOpenChange={(open) => !open && !busy && oncancel()}>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('customTables.delete.title', { name: table.plural })}</DialogTitle>
      <DialogDescription>{t('customTables.delete.text', { count: table.records ?? 0 })}</DialogDescription>
    </DialogHeader>
    <form
      class="space-y-1.5"
      id="ct-delete-form"
      onsubmit={(e) => {
        e.preventDefault();
        if (typed === table.name && !busy) onconfirm(typed);
      }}
    >
      <Label for="ct-delete-name">{t('customTables.delete.confirm', { name: table.name })}</Label>
      <Input id="ct-delete-name" class="font-mono" bind:value={typed} autocomplete="off" />
    </form>
    <DialogFooter>
      <Button variant="ghost" onclick={oncancel} disabled={busy}>{t('common.cancel')}</Button>
      <Button type="submit" form="ct-delete-form" variant="destructive" disabled={busy || typed !== table.name}>{t('customTables.delete')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
