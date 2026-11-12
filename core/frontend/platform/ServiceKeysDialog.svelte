<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Copy, Trash2 } from '@lucide/svelte';
  import Hint from '#design/Hint.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#design/ui/dialog/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import { ToggleGroup, type ToggleOption } from '#design/ui/toggle-group/index.ts';
  import { createServiceKey, loadServiceKeys, revokeServiceKey, type AccountInfo, type ServiceKey } from '#core/api/groups.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Die Schlüssel eines Dienstkontos (Core 1.3.8): anlegen - das Geheimnis steht nur einmal hier -, ansehen,
   * widerrufen. Nur ein Administrator, frisch angemeldet (der Server fragt nach).
   */
  let { account, onClose }: { account: AccountInfo; onClose: () => void } = $props();

  let keys = $state<ServiceKey[] | null>(null);
  let name = $state('');
  let scope = $state<'read' | 'write'>('write');
  let secret = $state('');
  let busy = $state(false);

  const SCOPES: ToggleOption<'read' | 'write'>[] = [
    { value: 'write', label: t('groups.service.keys.write'), hint: t('groups.service.keys.write.hint') },
    { value: 'read', label: t('groups.service.keys.read'), hint: t('groups.service.keys.read.hint') }
  ];

  onMount(async () => {
    try {
      keys = await loadServiceKeys(account.id);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      keys = [];
    }
  });

  async function create(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    try {
      const key = await createServiceKey(account.id, name.trim(), scope);
      secret = key.secret ?? '';
      keys = [key, ...(keys ?? [])];
      name = '';
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  async function revoke(key: ServiceKey) {
    const ok = await confirmAction({
      title: t('groups.service.keys.revoke.title', { name: key.name }),
      description: t('groups.service.keys.revoke.text'),
      confirmLabel: t('groups.service.keys.revoke'),
      destructive: true
    });
    if (!ok) return;
    try {
      await revokeServiceKey(account.id, key.id);
      keys = (keys ?? []).filter((k) => k.id !== key.id);
      toast.success(t('groups.service.keys.revoked', { name: key.name }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(secret);
      toast.success(t('groups.service.keys.copied'));
    } catch {
      toast.error(t('groups.service.keys.copyFailed'));
    }
  }

  const when = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(language.locale) : t('groups.service.keys.never'));
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('groups.service.keys.title', { name: account.service ?? account.username })}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      {#if secret}
        <div class="space-y-1.5 rounded-md border bg-muted/40 p-3">
          <p class="text-sm font-medium">{t('groups.service.keys.secret')}</p>
          <div class="flex gap-2">
            <Input readonly value={secret} class="font-mono text-xs" aria-label={t('groups.service.keys.secret')} />
            <Hint text={t('groups.service.keys.copy')}>
              <Button variant="ghost" size="icon" aria-label={t('groups.service.keys.copy')} onclick={copy}><Copy /></Button>
            </Hint>
          </div>
        </div>
      {/if}
      <form class="space-y-4" onsubmit={create}>
        <div class="space-y-1.5">
          <Label for="service-key-name">{t('groups.service.keys.name')}</Label>
          <Input id="service-key-name" bind:value={name} placeholder="n8n" maxlength={100} />
        </div>
        <ToggleGroup label={t('groups.service.keys.scope')} options={SCOPES} value={scope} onchange={(v) => (scope = v)} />
        <Button type="submit" disabled={busy || !name.trim()}>{t('groups.service.keys.create')}</Button>
      </form>
      {#if keys?.length}
        <ul class="divide-y rounded-md border">
          {#each keys as key (key.id)}
            <li class="flex items-center gap-2 px-3 py-2 text-sm">
              <span class="min-w-0 flex-1 truncate">{key.name} <span class="font-mono text-xs text-muted-foreground">{key.prefix}…</span></span>
              <span class="text-xs text-muted-foreground">{t('groups.service.keys.used', { when: when(key.last_used_at) })}</span>
              <Hint text={t('groups.service.keys.revoke')}>
                <Button variant="ghost" size="icon-sm" class="text-destructive" aria-label={t('groups.service.keys.revoke')} onclick={() => revoke(key)}><Trash2 /></Button>
              </Hint>
            </li>
          {/each}
        </ul>
      {/if}
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={onClose}>{t('common.close')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
