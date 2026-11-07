<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { Copy, KeyRound, Trash2, Check } from '@lucide/svelte';
  import { revokeKey, type AccessKey, type KeyOverview, type KeyScope } from '#core/api/keys.ts';
  import { createKey } from './api.ts';
  import Hint from '#core/design/Hint.svelte';
  import { canExport } from '#core/auth/auth.ts';

  /**
   * API-Schlüssel - eine Erweiterung des Core (`core.api_keys`), am Platz
   * `core.settings.interfaces` unter Einstellungen → Schnittstellen: die Adresse der API, ein
   * Beispiel und die eigenen Schlüssel. Das frisch angelegte Geheimnis hält die Seite
   * (`oncreated`), damit MCP es für Claude Code zeigen kann.
   */

  let {
    overview,
    fresh = null,
    onchange,
    oncreated
  }: {
    overview: KeyOverview | null;
    fresh?: { name: string; secret: string } | null;
    onchange: () => void | Promise<void>;
    oncreated: (fresh: { name: string; secret: string } | null) => void;
  } = $props();

  let name = $state('');
  let scope = $state<KeyScope>('write');
  let creating = $state(false);
  let copied = $state<string | null>(null);

  let keys = $derived(overview?.keys.filter((k) => k.kind === 'key') ?? []);
  let curlExample = $derived(
    overview
      ? `curl -H "Authorization: Bearer ${fresh?.secret ?? t('api.keyPlaceholder')}" "${overview.api_url}/db/crm_leads?limit=5"`
      : ''
  );

  async function copy(text: string, id: string) {
    try {
      await navigator.clipboard.writeText(text);
      copied = id;
      setTimeout(() => (copied = copied === id ? null : copied), 1500);
    } catch {
      toast.error(t('api.copyFailed'));
    }
  }

  async function handleCreate(event: SubmitEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    creating = true;
    try {
      const created = await createKey(name.trim(), scope);
      oncreated({ name: created.name, secret: created.secret });
      name = '';
      await onchange();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    } finally {
      creating = false;
    }
  }

  async function handleRevoke(key: AccessKey) {
    const confirmed = await confirmAction({
      title: t('api.keys.revoke.title', { name: key.name }),
      description: t('api.keys.revoke.text'),
      confirmLabel: t('api.keys.revoke.action'),
      destructive: true
    });
    if (!confirmed) return;
    try {
      await revokeKey(key.id);
      if (fresh && key.prefix && fresh.secret.startsWith(key.prefix)) oncreated(null);
      await onchange();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  function when(iso: string | null): string {
    if (!iso) return t('api.never');
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  }
</script>

{#snippet codeLine(text: string, id: string)}
  <div class="flex items-stretch gap-2">
    <code class="min-w-0 flex-1 overflow-x-auto rounded-md border bg-muted/50 px-3 py-2 font-mono text-xs whitespace-nowrap">{text}</code>
    <Button variant="outline" size="sm" class="h-auto px-2.5" aria-label={t('api.copy')} onclick={() => copy(text, id)}>
      {#if copied === id}<Check size={14} />{:else}<Copy size={14} />{/if}
    </Button>
  </div>
{/snippet}

{#snippet scopeBadge(value: KeyScope)}
  {#if value === 'write'}
    <Badge variant="secondary">{t('api.scope.write')}</Badge>
  {:else}
    <Badge variant="outline">{t('api.scope.read')}</Badge>
  {/if}
{/snippet}

<div class="space-y-8">
  <SettingsSection
    title="API"
    description={t('api.api.description')}
  >
    {#if overview}
      <div class="space-y-4">
        <div class="space-y-1.5">
          <Label>{t('api.address')}</Label>
          {@render codeLine(overview.api_url, 'api')}
        </div>
        <div class="space-y-1.5">
          <Label>{t('api.example')}</Label>
          {@render codeLine(curlExample, 'curl')}
        </div>
      </div>
    {/if}
  </SettingsSection>

  <SettingsSection
    title={t('api.keys.title')}
    description={t('api.keys.description')}
  >
    <div class="space-y-4">
      {#if fresh}
        <Alert variant="success">
          <KeyRound size={16} />
          <AlertTitle>{t('api.keys.created.title', { name: fresh.name })}</AlertTitle>
          <AlertDescription class="space-y-2">
            <p>{t('api.keys.created.text')}</p>
            {@render codeLine(fresh.secret, 'secret')}
          </AlertDescription>
        </Alert>
      {/if}

      <!-- Anlegen nur mit dem Recht „Daten exportieren“ (`core.export`) - der Server prüft es auch. -->
      {#if $canExport}
        <form class="flex flex-wrap items-end gap-3" onsubmit={handleCreate}>
          <div class="min-w-48 flex-1 space-y-1.5">
            <Label for="key-name">{t('api.keys.name')}</Label>
            <Input id="key-name" bind:value={name} placeholder={t('api.keys.namePlaceholder')} maxlength={100} />
          </div>
          <fieldset class="space-y-1.5">
            <legend class="text-sm font-medium">{t('api.keys.scope')}</legend>
            <div class="flex rounded-md border p-0.5" role="radiogroup">
              {#each [['write', 'api.scope.write'], ['read', 'api.scope.read']] as [value, label] (value)}
                <button
                  type="button"
                  role="radio"
                  aria-checked={scope === value}
                  class="rounded px-3 py-1.5 text-sm transition-colors {scope === value
                    ? 'bg-primary text-primary-foreground'
                    : 'text-muted-foreground hover:text-foreground'}"
                  onclick={() => (scope = value as KeyScope)}>{t(label)}</button
                >
              {/each}
            </div>
          </fieldset>
          <Button type="submit" disabled={creating || !name.trim()}>
            <KeyRound size={16} class="mr-2" /> {t('api.keys.create')}
          </Button>
        </form>
      {:else}
        <p class="text-sm text-muted-foreground">{t('core.api_keys.noRight')}</p>
      {/if}

      {#if keys.length > 0}
        <ul class="divide-y rounded-lg border">
          {#each keys as key (key.id)}
            <li class="flex flex-wrap items-center gap-3 px-4 py-3">
              <KeyRound size={16} class="text-muted-foreground" />
              <div class="min-w-0 flex-1">
                <p class="font-medium">{key.name}</p>
                <p class="text-xs text-muted-foreground">
                  <span class="font-mono">{key.prefix}…</span> · {t('api.keys.meta', { created: when(key.created_at), used: when(key.last_used_at) })}
                </p>
              </div>
              {#if key.paused}
                <Hint text={t('core.api_keys.pausedHint')}>
                  <Badge variant="outline" class="text-muted-foreground">{t('core.api_keys.paused')}</Badge>
                </Hint>
              {/if}
              {@render scopeBadge(key.scope)}
              <Button variant="ghost" size="sm" class="text-destructive" onclick={() => handleRevoke(key)}>
                <Trash2 size={14} class="mr-1.5" /> {t('api.keys.revoke.action')}
              </Button>
            </li>
          {/each}
        </ul>
      {:else if overview}
        <p class="text-sm text-muted-foreground">{t('api.keys.empty')}</p>
      {/if}
    </div>
  </SettingsSection>
</div>
