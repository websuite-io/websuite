<script lang="ts">
  import { get } from 'svelte/store';
  import { toast } from 'svelte-sonner';
  import { LoaderCircle } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { checkLink, createLink, updateLink, type LinkCheck, type SystemApp } from '#core/api/apps.ts';

  /**
   * Einen Link anlegen oder bearbeiten (`LinkedApp`, docs/roadmap/v1-3-1/links.md). Beim Tippen der
   * Adresse prüft der Server die Seite: erlaubt sie ein Fenster, wie heisst sie. Verbietet sie das
   * Fenster, ist der Schalter aus - von Hand lässt er sich wieder einschalten.
   */
  let {
    open = $bindable(false),
    link = null,
    onsaved
  }: {
    open?: boolean;
    /** Bearbeiten; ohne: anlegen. */
    link?: SystemApp | null;
    /** `created`: Kennung des neuen Links (`link.<id>`). */
    onsaved: (apps: SystemApp[], created?: string) => void;
  } = $props();

  let label = $state('');
  let url = $state('');
  let inWindow = $state(true);
  /** Hat jemand den Schalter selbst gestellt? Dann stellt die Prüfung ihn nicht mehr um. */
  let touched = $state(false);
  let shared = $state(false);
  let busy = $state(false);
  let check = $state<LinkCheck | null>(null);
  let checking = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let checkedUrl = '';

  const isStaff = $derived(Boolean(get(currentUser)?.is_staff));

  $effect(() => {
    if (!open) return;
    label = link?.label ?? '';
    url = link?.url ?? '';
    inWindow = link?.in_window ?? true;
    shared = false;
    touched = Boolean(link);
    check = link && link.frameable !== undefined ? { reachable: true, frameable: link.frameable ?? null, detail: link.frame_detail ?? '', title: '' } : null;
    checkedUrl = link?.url ?? '';
  });

  function schedule() {
    clearTimeout(timer);
    timer = setTimeout(runCheck, 600);
  }

  async function runCheck() {
    const target = url.trim();
    if (!/^https?:\/\/[^/]+/.test(target) || target === checkedUrl) return;
    checkedUrl = target;
    checking = true;
    try {
      const result = await checkLink(target);
      if (url.trim() !== target) return;
      check = result;
      if (!touched && result.frameable === false) inWindow = false;
      if (!touched && result.frameable === true) inWindow = true;
    } catch {
      check = null;
    } finally {
      checking = false;
    }
  }

  async function save() {
    busy = true;
    try {
      if (link) {
        const id = link.id.replace(/^link\./, '');
        onsaved(await updateLink(id, { label: label.trim(), url: url.trim(), in_window: inWindow }));
      } else {
        const result = await createLink({ label: label.trim(), url: url.trim(), in_window: inWindow, shared: isStaff && shared });
        onsaved(result.apps, result.created);
      }
      toast.success(t('looks.linkSaved'));
      open = false;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{link ? t('looks.editLink') : t('looks.addLink')}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <label class="text-sm font-medium" for="link-url">{t('looks.linkUrl')}</label>
        <Input id="link-url" type="url" bind:value={url} placeholder="https://" oninput={schedule} onblur={runCheck} />
      </div>
      <div class="space-y-1.5">
        <span class="flex items-center gap-1.5">
          <label class="text-sm font-medium" for="link-label">{t('looks.linkLabel')}</label>
          <InfoHint text={t('looks.linkLabelHint')} />
        </span>
        <Input id="link-label" bind:value={label} placeholder={check?.title || 'Bitwarden'} />
      </div>
      <div class="space-y-1.5">
        <div class="flex items-center justify-between gap-2">
          <span class="flex items-center gap-1.5 text-sm font-medium">
            {t('looks.inWindow')}
            <InfoHint text={t('looks.inWindowHint')} />
          </span>
          <Switch
            checked={inWindow}
            onCheckedChange={(v) => {
              inWindow = v;
              touched = true;
            }}
            aria-label={t('looks.inWindow')}
          />
        </div>
        {#if checking}
          <p class="flex items-center gap-1.5 text-xs text-muted-foreground">
            <LoaderCircle class="size-3 animate-spin motion-reduce:animate-none" />{t('looks.checking')}
          </p>
        {:else if check}
          <p class="flex items-center gap-1.5 text-xs text-muted-foreground">
            <span
              class="size-2 shrink-0 rounded-full {check.frameable === true ? 'bg-success' : check.frameable === false ? 'bg-warning' : 'bg-muted-foreground/40'}"
            ></span>
            {check.frameable === true ? t('looks.frameOk') : check.frameable === false ? t('looks.frameDenied') : t('looks.unreachable')}
            {#if check.detail}<InfoHint text={check.detail} />{/if}
          </p>
        {/if}
      </div>
      {#if isStaff && !link}
        <div class="flex items-center justify-between gap-2">
          <span class="flex items-center gap-1.5 text-sm font-medium">
            {t('looks.shared')}
            <InfoHint text={t('looks.sharedHint')} />
          </span>
          <Switch checked={shared} onCheckedChange={(v) => (shared = v)} aria-label={t('looks.shared')} />
        </div>
      {/if}
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button disabled={busy || !url.trim()} onclick={save}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
