<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { goto } from '$app/navigation';
  import { GitBranch, LibraryBig, Pencil, Plus, Trash2, Upload } from '@lucide/svelte';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { installModule } from '#core/api/modules.ts';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { addSource, changeSource, loadSources, removeSource, type StoreSourceEntry } from '../lib/api';

  /**
   * Einstellungen des Store (Store 0.2): Community-Quellen hinterlegen - ein Katalog oder ein
   * Git-Repository - und ein Paket als ZIP hochladen. Die Module von WebSuite brauchen keine Quelle,
   * sie kommen mit ihrem Update. Nur für Administratoren; jede Änderung verlangt eine frische Anmeldung.
   */
  let list = $state<StoreSourceEntry[] | null>(null);
  let failed = $state('');
  let fileInput = $state<HTMLInputElement | null>(null);

  // Der Dialog „Quelle hinzufügen“ / „Quelle ändern“.
  let open = $state(false);
  let editing = $state<StoreSourceEntry | null>(null);
  let kind = $state<'git' | 'catalog'>('git');
  let url = $state('');
  let label = $state('');
  let forge = $state('forgejo');
  let requireSignature = $state(false);
  let signer = $state('');
  let auto = $state(false);
  let saving = $state(false);
  let fieldError = $state('');

  const knownHost = $derived(/^https:\/\/(github\.com|gitlab\.com)\//i.test(url.trim()));

  onMount(async () => {
    if (!(await requireUser())) return;
    await refresh();
  });

  async function refresh() {
    try {
      list = await loadSources();
      failed = '';
    } catch (e) {
      failed = t(e instanceof Error ? e.message : String(e));
    }
  }

  function openNew() {
    editing = null;
    kind = 'git';
    url = '';
    label = '';
    forge = 'forgejo';
    requireSignature = false;
    signer = '';
    auto = false;
    fieldError = '';
    open = true;
  }

  function openEdit(source: StoreSourceEntry) {
    editing = source;
    kind = source.kind;
    url = source.url;
    label = source.label;
    forge = source.forge || 'forgejo';
    requireSignature = source.requireSignature;
    signer = source.signer;
    auto = source.auto;
    fieldError = '';
    open = true;
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    fieldError = '';
    try {
      const options = { label, require_signature: requireSignature, signer: requireSignature ? signer : '', auto: requireSignature && auto };
      if (editing) await changeSource(editing.id, options);
      else await addSource({ kind, url, ...(kind === 'git' ? { forge } : {}), ...options });
      toast.success(t(editing ? 'store.sources.changed' : 'store.sources.added'));
      open = false;
      await refresh();
    } catch (e) {
      fieldError = t(e instanceof Error ? e.message : String(e));
    } finally {
      saving = false;
    }
  }

  async function remove(source: StoreSourceEntry) {
    const ok = await confirmAction({
      title: t('store.sources.removeTitle', { name: source.label }),
      description: t('store.sources.removeHint'),
      confirmLabel: t('store.sources.remove'),
      destructive: true
    });
    if (!ok) return;
    try {
      await removeSource(source.id);
      toast.success(t('store.sources.removed'));
      await refresh();
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }

  /** Ein Paket von der Platte - der Store verfolgt den Auftrag weiter. */
  async function upload(event: Event) {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    (event.target as HTMLInputElement).value = '';
    try {
      const job = await installModule(file);
      await goto(`/store?job=${encodeURIComponent(job.id)}`);
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }
</script>

<svelte:head><title>{t('store.settings.title')} - {BRAND.name}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('store.settings.title')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('store.settings.adminOnly')}</p>
    {:else}
      <section class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="flex items-center gap-1.5 text-lg font-semibold tracking-tight">
            {t('store.sources.title')}<InfoHint text={t('store.sources.hint', { brand: BRAND.name })} />
          </h2>
          <Button onclick={openNew}><Plus />{t('store.sources.add')}</Button>
        </div>
        {#if failed}
          <p class="text-sm text-destructive">{failed}</p>
        {:else if list === null}
          <Skeleton class="h-20 w-full rounded-lg" />
        {:else if list.length === 0}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('store.sources.empty')}</div>
        {:else}
          <ul class="divide-y rounded-lg border bg-card">
            {#each list as source (source.id)}
              <li class="flex items-center gap-3 p-4 sm:px-5">
                <span class="flex size-9 shrink-0 items-center justify-center rounded-md border bg-muted/40 text-muted-foreground">
                  {#if source.kind === 'git'}<GitBranch class="size-4" />{:else}<LibraryBig class="size-4" />{/if}
                </span>
                <div class="min-w-0 flex-1">
                  <p class="truncate text-sm font-medium">{source.label}</p>
                  <p class="truncate text-xs text-muted-foreground">{source.url}</p>
                </div>
                <div class="hidden flex-wrap justify-end gap-1 sm:flex">
                  <Badge variant="outline">{t(source.kind === 'git' ? 'store.sources.kind.git' : 'store.sources.kind.catalog')}</Badge>
                  {#if source.requireSignature}<Badge variant="success">{t('store.sources.signed')}</Badge>{/if}
                  {#if source.auto}<Badge variant="info">{t('store.sources.auto')}</Badge>{/if}
                  {#if source.operator}<Badge variant="secondary">{t('store.origin.operator')}</Badge>{/if}
                </div>
                {#if !source.operator}
                  <div class="flex shrink-0 gap-1">
                    <Hint text={t('store.sources.edit')}>
                      <Button variant="ghost" size="icon" onclick={() => openEdit(source)} aria-label={t('store.sources.edit')}><Pencil /></Button>
                    </Hint>
                    <Hint text={t('store.sources.remove')}>
                      <Button variant="ghost" size="icon" onclick={() => remove(source)} aria-label={t('store.sources.remove')}><Trash2 /></Button>
                    </Hint>
                  </div>
                {/if}
              </li>
            {/each}
          </ul>
        {/if}
      </section>

      <SettingsSection title={t('store.upload.section')} description={t('store.upload.hint')}>
        <input bind:this={fileInput} type="file" accept=".zip,application/zip" class="hidden" onchange={upload} />
        <div class="flex flex-wrap gap-2">
          <Button variant="outline" onclick={() => fileInput?.click()}><Upload />{t('store.upload')}</Button>
        </div>
      </SettingsSection>

      <ModuleExtensions module="store" />
    {/if}
  </div>
</PageShell>

<Dialog.Root bind:open>
  <Dialog.Content class="max-h-[85vh] overflow-y-auto sm:max-w-lg">
    <Dialog.Header>
      <Dialog.Title>{t(editing ? 'store.sources.editTitle' : 'store.sources.addTitle')}</Dialog.Title>
    </Dialog.Header>
    <form class="space-y-4" onsubmit={save}>
      {#if !editing}
        <div class="space-y-1.5">
          <Label for="source-kind" class="flex items-center gap-1">{t('store.sources.kind')}<InfoHint text={t('store.sources.kindHint')} /></Label>
          <select id="source-kind" bind:value={kind} class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
            <option value="git">{t('store.sources.kind.git')}</option>
            <option value="catalog">{t('store.sources.kind.catalog')}</option>
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="source-url">{t('store.sources.url')}</Label>
          <Input id="source-url" type="url" required bind:value={url} placeholder={kind === 'git' ? 'https://github.com/anna/kunde' : 'https://example.org/katalog.json'} />
        </div>
        {#if kind === 'git' && url && !knownHost}
          <div class="space-y-1.5">
            <Label for="source-forge">{t('store.sources.forge')}</Label>
            <select id="source-forge" bind:value={forge} class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="forgejo">Forgejo / Gitea</option>
              <option value="gitlab">GitLab</option>
            </select>
          </div>
        {/if}
      {/if}
      <div class="space-y-1.5">
        <Label for="source-label">{t('store.sources.label')}</Label>
        <Input id="source-label" bind:value={label} maxlength={60} />
      </div>
      <div class="flex items-center gap-2">
        <Switch id="source-signature" bind:checked={requireSignature} />
        <Label for="source-signature">{t('store.sources.requireSignature')}</Label>
        <InfoHint text={t(kind === 'git' ? 'store.sources.signatureHintGit' : 'store.sources.signatureHintCatalog')} />
      </div>
      {#if requireSignature}
        <div class="space-y-1.5">
          <Label for="source-signer" class="flex items-center gap-1">{t('store.sources.signer')}<InfoHint text={t('store.sources.signerHint')} /></Label>
          <Textarea id="source-signer" bind:value={signer} rows={2} class="font-mono text-xs" placeholder="ssh-ed25519 AAAA… name" />
        </div>
      {/if}
      <div class="flex items-center gap-2">
        <Switch id="source-auto" bind:checked={auto} disabled={!requireSignature} />
        <Label for="source-auto">{t('store.sources.autoLabel')}</Label>
        <InfoHint text={t('store.sources.autoHint')} />
      </div>
      {#if fieldError}<p class="text-sm text-destructive" role="alert">{fieldError}</p>{/if}
      <Dialog.Footer class="gap-2">
        <Button type="button" variant="outline" onclick={() => (open = false)}>{t('store.sources.cancel')}</Button>
        <Button type="submit" disabled={saving}>{t(editing ? 'store.sources.save' : 'store.sources.addShort')}</Button>
      </Dialog.Footer>
    </form>
  </Dialog.Content>
</Dialog.Root>
