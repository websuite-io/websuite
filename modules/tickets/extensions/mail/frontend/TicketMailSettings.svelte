<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { csrfToken } from '#core/api/csrf.ts';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * In den Einstellungen der Tickets: aus welchen Postfächern Tickets entstehen - und mit welcher
   * Kategorie (Ticket 0.6), nach der die Regeln sie einer Warteschlange zuweisen.
   */
  interface Box {
    id: string;
    label: string;
    active: boolean;
    tickets: boolean;
    category?: string;
  }

  interface Category {
    key: string;
    label: string;
  }

  let boxes = $state<Box[] | null>(null);
  let categories = $state<Category[]>([]);

  onMount(async () => {
    const response = await apiFetch('/api/tickets/mail/settings');
    boxes = response.ok ? ((await readJson<{ mailboxes: Box[] }>(response))?.mailboxes ?? []) : null;
    const routing = await apiFetch('/api/tickets/routing');
    if (routing.ok) {
      const data = await readJson<{ categories: Category[]; companies?: Record<string, { categories: Category[] }> }>(routing);
      const all = [...(data?.categories ?? []), ...Object.values(data?.companies ?? {}).flatMap((c) => c.categories)];
      categories = [...new Map(all.map((c) => [c.key, c])).values()];
    }
  });

  async function toggle(box: Box, on: boolean, category = box.category ?? '') {
    if (!boxes) return;
    const ids = boxes.filter((b) => (b.id === box.id ? on : b.tickets)).map((b) => b.id);
    const chosen = Object.fromEntries(boxes.map((b) => [b.id, b.id === box.id ? category : (b.category ?? '')]));
    const response = await apiFetch('/api/tickets/mail/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ mailbox_ids: ids, categories: chosen })
    });
    const data = await readJson<{ mailboxes: Box[] }>(response);
    if (!response.ok) {
      toast.error(failureMessage(response, data));
      return;
    }
    boxes = data?.mailboxes ?? boxes;
    toast.success(t('tickets.mail.settings.saved'));
  }
</script>

{#if boxes}
  <SettingsSection title={t('tickets.mail.settings.title')} description={t('tickets.mail.settings.hint')}>
    {#if !boxes.length}
      <p class="text-sm text-muted-foreground">{t('tickets.mail.settings.none')}</p>
    {:else}
      <div class="space-y-4">
        {#each boxes as box (box.id)}
          <div class="flex items-center justify-between gap-2">
            <Label for="tickets-mail-{box.id}">
              {box.label}{#if !box.active}<span class="ml-1 text-xs text-muted-foreground">({t('tickets.mail.settings.off')})</span>{/if}
            </Label>
            <div class="flex shrink-0 items-center gap-2">
              {#if box.tickets && categories.length}
                <select
                  class="h-9 max-w-40 rounded-md border border-input bg-background px-2 text-sm"
                  aria-label={t('tickets.mail.settings.category')}
                  value={box.category ?? ''}
                  onchange={(e) => toggle(box, true, e.currentTarget.value)}
                >
                  <option value="">{t('tickets.mail.settings.noCategory')}</option>
                  {#each categories as c (c.key)}<option value={c.key}>{c.label}</option>{/each}
                </select>
              {/if}
              <Switch id="tickets-mail-{box.id}" checked={box.tickets} onCheckedChange={(on: boolean) => toggle(box, on)} />
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </SettingsSection>
{/if}
