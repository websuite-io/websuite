<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadPersonalTemplates, savePersonalTemplates, type TicketTemplate } from '../lib/api';
  import TemplateItems from './TemplateItems.svelte';

  /** Die eigenen Textbausteine (Ticket 0.7) - nur für das eigene Konto, neben denen des Unternehmens. */
  let { open = $bindable(false), onsaved }: { open?: boolean; onsaved?: () => void } = $props();

  let items = $state<TicketTemplate[] | null>(null);
  let busy = $state(false);

  $effect(() => {
    if (!open) return;
    items = null;
    loadPersonalTemplates()
      .then((found) => (items = found.map((i) => ({ ...i }))))
      .catch((e) => toast.error((e as Error).message));
  });

  async function save() {
    if (!items) return;
    busy = true;
    try {
      items = (await savePersonalTemplates(items.filter((i) => i.name.trim() || i.body.trim()))).map((i) => ({ ...i }));
      toast.success(t('tickets.templates.saved'));
      onsaved?.();
      open = false;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="max-h-[90vh] overflow-y-auto sm:max-w-xl">
    <DialogHeader>
      <DialogTitle>{t('tickets.templates.personal')}</DialogTitle>
    </DialogHeader>
    {#if items === null}
      <Skeleton class="h-32 w-full" />
    {:else}
      <TemplateItems bind:items />
    {/if}
    <DialogFooter class="gap-2">
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button onclick={save} disabled={busy || items === null}>{t('tickets.templates.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
