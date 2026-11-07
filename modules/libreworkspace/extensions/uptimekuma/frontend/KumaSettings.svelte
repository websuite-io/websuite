<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { apiFetch, readJson } from '#core/api/http.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadKuma, saveKuma, testKuma, type KumaSettings } from './api';

  /**
   * Uptime Kuma einrichten (Platz `libreworkspace.settings`, nur Administratoren): Adresse und
   * API-Schlüssel, danach je Monitor die App, zu der er gehört. Der Schlüssel kommt nie zurück.
   */
  let settings = $state<KumaSettings | null>(null);
  let url = $state('');
  let key = $state('');
  let saving = $state(false);
  let monitors = $state<string[]>([]);
  let apps = $state<{ id: string; name: string }[]>([]);
  const NONE = '-';

  async function test() {
    const result = await testKuma();
    monitors = result.monitors;
    return result;
  }

  onMount(async () => {
    try {
      settings = await loadKuma();
      url = settings.url;
      if (settings.url && settings.has_key) await test().catch(() => {});
      const response = await apiFetch('/api/libreworkspace/apps');
      const data = await readJson<{ apps: { id: string; name: string; installed: boolean }[] }>(response);
      apps = (data?.apps ?? []).filter((a) => a.installed).map((a) => ({ id: a.id, name: a.name }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    try {
      settings = await saveKuma({ url: url.trim(), key: key.trim() });
      key = '';
      const result = await test();
      if (result.ok) toast.success(t('libreworkspace.uptimekuma.saved', { count: result.monitors.length }));
      else toast.error(t('libreworkspace.uptimekuma.failed'), { description: result.detail });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function assign(monitor: string, app: string) {
    if (!settings) return;
    const next = { ...settings.apps };
    if (app === NONE) delete next[monitor];
    else next[monitor] = app;
    try {
      settings = await saveKuma({ url: settings.url, apps: next });
      toast.success(t('libreworkspace.uptimekuma.mappingSaved'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const appName = (id: string | undefined) => apps.find((a) => a.id === id)?.name ?? id ?? t('libreworkspace.uptimekuma.noApp');
</script>

{#if !settings}
  <Skeleton class="h-32 w-full" />
{:else}
  <SettingsSection title={t('libreworkspace.uptimekuma.title')} description={t('libreworkspace.uptimekuma.hint')}>
    <form class="space-y-4" onsubmit={save}>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="kuma-url">{t('libreworkspace.uptimekuma.url')}</Label>
          <Input id="kuma-url" bind:value={url} placeholder="https://status.example.org" autocomplete="off" />
        </div>
        <div class="space-y-1.5">
          <Label for="kuma-key">{t('libreworkspace.uptimekuma.key')}</Label>
          <Input id="kuma-key" type="password" bind:value={key} autocomplete="new-password"
            placeholder={settings.has_key ? t('libreworkspace.uptimekuma.keyStored') : ''} />
        </div>
      </div>
      <div class="flex justify-end gap-2">
        <Button type="submit" disabled={saving}>{t('libreworkspace.uptimekuma.save')}</Button>
      </div>
    </form>
  </SettingsSection>
  {#if monitors.length}
    <SettingsSection title={t('libreworkspace.uptimekuma.mapping')} description={t('libreworkspace.uptimekuma.mappingHint')} card={false}>
      <ul class="divide-y rounded-lg border bg-card">
        {#each monitors as monitor (monitor)}
          <li class="flex flex-wrap items-center justify-between gap-2 px-4 py-2 text-sm">
            <span class="min-w-0 truncate">{monitor}</span>
            <Select.Root type="single" value={settings.apps[monitor] ?? NONE} onValueChange={(v) => v && void assign(monitor, v)}>
              <Select.Trigger class="w-48" aria-label={t('libreworkspace.uptimekuma.mapping')}>{appName(settings.apps[monitor])}</Select.Trigger>
              <Select.Content>
                <Select.Item value={NONE}>{t('libreworkspace.uptimekuma.noApp')}</Select.Item>
                {#each apps as app (app.id)}
                  <Select.Item value={app.id}>{app.name}</Select.Item>
                {/each}
              </Select.Content>
            </Select.Root>
          </li>
        {/each}
      </ul>
    </SettingsSection>
  {/if}
{/if}
