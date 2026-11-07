<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RotateCcw, Trash2, Upload } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { ICON_NAMES, iconName, type IconName } from '#core/shell/registry.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { systemApps } from '#core/shell/systemApps.svelte.ts';
  import { loadLooks, resetLook, saveLook, uploadLookImage, type AppLooks } from '#core/api/looks.ts';
  import { deleteLink, type SystemApp } from '#core/api/apps.ts';
  import SettingsSection from '../SettingsSection.svelte';

  /**
   * Einstellungen → Module und Apps: je Modul und je App des Systems ein eigener Name und ein
   * eigenes Symbol oder Logo (`platform/looks_api.py`), dazu Apps nur mit Adresse
   * eintragen (`platform/apps_api.py`). Wirkt sofort und für alle.
   */

  /** Eine Zeile: Kennung, mitgelieferter Name und mitgeliefertes Symbol. */
  interface Row {
    id: string;
    label: string;
    icon: IconName;
    image?: string;
    /** Nur eingetragene Apps lassen sich hier entfernen. */
    linkId?: string;
  }

  let looks = $state<AppLooks>({});
  let busy = $state('');
  /** Was im Namensfeld steht, solange es nicht gespeichert ist. */
  let names = $state<Record<string, string>>({});

  const moduleRows = $derived<Row[]>(modules.plain.map((m) => ({ id: m.id, label: m.label, icon: m.icon })));
  const appRows = $derived<Row[]>(
    systemApps.plain.map((a) => ({
      id: a.id,
      label: a.label,
      icon: iconName(a.icon || 'Globe'),
      image: a.image || undefined,
      linkId: a.origin === 'link' ? a.id.slice('link.'.length) : undefined
    }))
  );

  onMount(async () => {
    try {
      const [next] = await Promise.all([loadLooks(), systemApps.reload()]);
      apply(next);
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  function apply(next: AppLooks) {
    looks = next;
    modules.setLooks(next);
    names = Object.fromEntries([...moduleRows, ...appRows].map((row) => [row.id, next[row.id]?.label ?? '']));
  }

  async function run(id: string, action: () => Promise<AppLooks>, done: string) {
    busy = id;
    try {
      apply(await action());
      toast.success(t(done));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  function saveName(row: Row) {
    const label = (names[row.id] ?? '').trim();
    if (label === (looks[row.id]?.label ?? '')) return;
    void run(row.id, () => saveLook(row.id, { label }), 'looks.saved');
  }

  function upload(row: Row, input: HTMLInputElement) {
    const file = input.files?.[0];
    input.value = '';
    if (file) void run(row.id, () => uploadLookImage(row.id, file), 'looks.saved');
  }

  function linked(list: SystemApp[]) {
    systemApps.set(list);
    names = { ...names, ...Object.fromEntries(list.filter((a) => !(a.id in names)).map((a) => [a.id, ''])) };
  }

  async function remove(row: Row) {
    if (!row.linkId) return;
    const ok = await confirmAction({
      title: t('looks.removeTitle', { app: row.label }),
      description: t('looks.removeText'),
      confirmLabel: t('looks.remove'),
      destructive: true
    });
    if (!ok) return;
    busy = row.id;
    try {
      linked(await deleteLink(row.linkId));
      if (changed(row.id)) apply(await resetLook(row.id));
      toast.success(t('looks.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  const changed = (id: string) => Boolean(looks[id]?.label || looks[id]?.icon || looks[id]?.image);
</script>

{#snippet row(item: Row)}
  {@const look = looks[item.id]}
  {@const Current = icon(look?.icon || item.icon)}
  {@const image = look?.image || item.image}
  <li class="flex flex-wrap items-center gap-2 py-2.5 first:pt-0 last:pb-0">
    <Popover.Root>
      <Popover.Trigger>
        {#snippet child({ props })}
          <Hint text={t('looks.pickIcon')}>
            <Button {...props} variant="ghost" size="icon" class="size-10" aria-label={t('looks.pickIcon')} disabled={busy === item.id}>
              {#if image}
                <img src={image} alt="" class="size-7 rounded-md object-contain" />
              {:else}
                <Current class="size-5" />
              {/if}
            </Button>
          </Hint>
        {/snippet}
      </Popover.Trigger>
      <Popover.Content class="w-72">
        <div class="grid grid-cols-7 gap-1">
          {#each ICON_NAMES as name (name)}
            {@const Option = icon(name)}
            <Button
              variant={(look?.icon || item.icon) === name && !look?.image ? 'secondary' : 'ghost'}
              size="icon"
              class="size-8"
              aria-label={name}
              title={name}
              onclick={() => run(item.id, () => saveLook(item.id, { icon: name === item.icon ? '' : name }), 'looks.saved')}
            >
              <Option class="size-4" />
            </Button>
          {/each}
        </div>
      </Popover.Content>
    </Popover.Root>

    <Input
      class="h-9 min-w-40 flex-1"
      placeholder={item.label}
      aria-label={t('looks.name', { app: item.label })}
      bind:value={names[item.id]}
      disabled={busy === item.id}
      onblur={() => saveName(item)}
      onkeydown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
    />

    <div class="flex gap-2">
      <Hint text={t('looks.upload')}>
        <label class="inline-flex size-9 cursor-pointer items-center justify-center rounded-md transition-colors hover:bg-accent">
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            class="sr-only"
            aria-label={t('looks.upload')}
            disabled={busy === item.id}
            onchange={(e) => upload(item, e.currentTarget)}
          />
          <Upload class="size-4" />
        </label>
      </Hint>
      {#if changed(item.id)}
        <Hint text={t('looks.reset')}>
          <Button
            variant="ghost"
            size="icon"
            class="size-9"
            aria-label={t('looks.reset')}
            disabled={busy === item.id}
            onclick={() => run(item.id, () => resetLook(item.id), 'looks.resetDone')}
          >
            <RotateCcw class="size-4" />
          </Button>
        </Hint>
      {/if}
      {#if item.linkId}
        <Hint text={t('looks.remove')}>
          <Button variant="ghost" size="icon" class="size-9" aria-label={t('looks.remove')} disabled={busy === item.id} onclick={() => remove(item)}>
            <Trash2 class="size-4" />
          </Button>
        </Hint>
      {/if}
    </div>
  </li>
{/snippet}

<div class="space-y-8">
  <SettingsSection title={t('looks.title')} description={t('looks.hint')}>
    <ul class="divide-y">
      {#each moduleRows as item (item.id)}
        {@render row(item)}
      {/each}
    </ul>
  </SettingsSection>

  <SettingsSection title={t('looks.systemTitle')} description={t('looks.systemHint')}>
    <div class="space-y-4">
      {#if appRows.length}
        <ul class="divide-y">
          {#each appRows as item (item.id)}
            {@render row(item)}
          {/each}
        </ul>
      {:else}
        <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('looks.systemEmpty')}</p>
      {/if}
    </div>
  </SettingsSection>
</div>

