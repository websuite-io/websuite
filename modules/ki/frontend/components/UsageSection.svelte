<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RotateCw } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadUsage, saveAccountLimit, type UsageOverview, type UsageRow } from '../api';

  /**
   * Verbrauch je Konto (KI 1.0) - heute und in sieben Tagen, gezählt am Server (`backend/limits.py`).
   * Je Konto eine eigene Grenze für Anfragen und Token am Tag: leer heißt die Vorgabe oben, 0 keine
   * Grenze. Gespeichert wird beim Verlassen des Felds.
   */
  let overview = $state<UsageOverview | null>(null);
  let drafts = $state<Record<number, { requests: string; tokens: string }>>({});
  let busy = $state(false);

  const number = (value: number) => new Intl.NumberFormat(language.locale).format(value);
  const asText = (value: number | null) => (value === null ? '' : String(value));

  export async function reload() {
    busy = true;
    try {
      overview = await loadUsage();
      drafts = Object.fromEntries(
        overview.accounts.map((row) => [row.id, { requests: asText(row.daily_requests), tokens: asText(row.daily_tokens) }])
      );
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      busy = false;
    }
  }

  onMount(reload);

  function parsed(text: string): number | null | undefined {
    const raw = text.trim();
    if (!raw) return null;
    return /^\d+$/.test(raw) ? Number(raw) : undefined;
  }

  async function save(row: UsageRow) {
    const draft = drafts[row.id];
    const requests = parsed(draft.requests);
    const tokens = parsed(draft.tokens);
    if (requests === undefined || tokens === undefined) {
      toast.error(t('ki.usage.invalid'));
      return;
    }
    if (requests === row.daily_requests && tokens === row.daily_tokens) return;
    try {
      await saveAccountLimit(row.id, { daily_requests: requests, daily_tokens: tokens });
      row.daily_requests = requests;
      row.daily_tokens = tokens;
      toast.success(t('ki.usage.saved', { name: row.name }));
    } catch (error) {
      toast.error((error as Error).message);
    }
  }

  const limitText = (value: number) => (value ? number(value) : t('ki.limits.none'));
</script>

<SettingsSection title={t('ki.usage.title')} description={t('ki.usage.hint')}>
  {#if !overview}
    <Skeleton class="h-32 w-full" />
  {:else}
    <div class="space-y-4">
      <div class="flex items-center justify-between gap-2">
        <span class="text-sm font-medium" data-testid="ki-usage-server">
          {t('ki.usage.server', { requests: number(overview.server.requests), tokens: number(overview.server.tokens) })}
        </span>
        <Hint text={t('ki.usage.reload')}>
          <Button variant="ghost" size="icon" aria-label={t('ki.usage.reload')} disabled={busy} onclick={reload}>
            <RotateCw class="size-4" />
          </Button>
        </Hint>
      </div>
      {#if overview.accounts.length === 0}
        <div class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('ki.usage.empty')}</div>
      {:else}
        <Table.Root>
          <Table.Header>
            <Table.Row>
              <Table.Head>{t('ki.usage.account')}</Table.Head>
              <Table.Head class="text-right">{t('ki.usage.today')}</Table.Head>
              <Table.Head class="hidden text-right sm:table-cell">{t('ki.usage.week')}</Table.Head>
              <Table.Head>{t('ki.usage.limitRequests')}</Table.Head>
              <Table.Head>{t('ki.usage.limitTokens')}</Table.Head>
            </Table.Row>
          </Table.Header>
          <Table.Body>
            {#each overview.accounts as row (row.id)}
              <Table.Row data-testid="ki-usage-row">
                <Table.Cell class="max-w-40 truncate font-medium" title={row.username}>{row.name}</Table.Cell>
                <Table.Cell class="text-right tabular-nums">
                  {number(row.requests)}<span class="block text-xs text-muted-foreground">{t('ki.usage.tokens', { count: number(row.tokens) })}</span>
                </Table.Cell>
                <Table.Cell class="hidden text-right tabular-nums sm:table-cell">
                  {number(row.requests_week)}<span class="block text-xs text-muted-foreground">{t('ki.usage.tokens', { count: number(row.tokens_week) })}</span>
                </Table.Cell>
                <Table.Cell>
                  <Input
                    inputmode="numeric"
                    pattern="[0-9]*"
                    class="h-9 w-24"
                    aria-label="{row.name} - {t('ki.usage.limitRequests')}"
                    placeholder={limitText(overview.limits.daily_requests)}
                    bind:value={drafts[row.id].requests}
                    onchange={() => save(row)}
                  />
                </Table.Cell>
                <Table.Cell>
                  <Input
                    inputmode="numeric"
                    pattern="[0-9]*"
                    class="h-9 w-28"
                    aria-label="{row.name} - {t('ki.usage.limitTokens')}"
                    placeholder={limitText(overview.limits.daily_tokens)}
                    bind:value={drafts[row.id].tokens}
                    onchange={() => save(row)}
                  />
                </Table.Cell>
              </Table.Row>
            {/each}
          </Table.Body>
        </Table.Root>
      {/if}
    </div>
  {/if}
</SettingsSection>
