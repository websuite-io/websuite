<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { csrfToken } from '#core/api/csrf.ts';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
  import { Alert, AlertDescription } from '#design/ui/alert/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Skeleton } from '#design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import SettingsSection from './SettingsSection.svelte';

  /**
   * Einstellungen → Daten → Aufbewahrung (Core 1.3.8): je Tabelle, nach wie vielen Tagen der Server sie
   * löscht (`platform/retention.py`); 0 heißt nie. Nur für Administratoren, gespeichert beim Verlassen des Felds.
   */
  interface Entry {
    name: string;
    module: string;
    label: string;
    default: number;
    days: number;
  }

  let entries = $state<Entry[] | null>(null);
  let error = $state('');

  async function parse<T>(response: Response): Promise<T> {
    const body = await readJson<T>(response);
    if (!response.ok || !body) throw new Error(failureMessage(response, body));
    return body;
  }

  onMount(async () => {
    try {
      entries = await parse<Entry[]>(await apiFetch('/api/retention'));
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  async function save(entry: Entry, value: string) {
    const days = Number(value);
    if (!Number.isInteger(days) || days < 0 || days === entry.days) return;
    try {
      entries = await parse<Entry[]>(
        await apiFetch(`/api/retention/${encodeURIComponent(entry.name)}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
          body: JSON.stringify({ days })
        })
      );
      toast.success(t(days === 0 ? 'retention.saved.never' : 'retention.saved', { name: t(entry.label), days }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      entries = [...(entries ?? [])];
    }
  }
</script>

<SettingsSection title={t('retention.title')} description={t('retention.description')}>
  {#if error}
    <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>
  {:else if !entries}
    <Skeleton class="h-20 w-full" />
  {:else if !entries.length}
    <p class="text-sm text-muted-foreground">{t('retention.none')}</p>
  {:else}
    <ul class="divide-y">
      {#each entries as entry (entry.name)}
        <li class="flex flex-wrap items-center gap-2 py-2">
          <label for="retention-{entry.name}" class="min-w-0 flex-1 text-sm font-medium">{t(entry.label)}</label>
          <div class="flex items-center gap-2">
            <Input
              id="retention-{entry.name}"
              type="number"
              min="0"
              max="3650"
              class="w-24 text-right tabular-nums"
              value={String(entry.days)}
              onchange={(e) => save(entry, (e.currentTarget as HTMLInputElement).value)}
            />
            <span class="w-20 text-sm text-muted-foreground">
              {entry.days === 0 ? t('retention.never') : t('retention.days')}
            </span>
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</SettingsSection>
