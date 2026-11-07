<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { setModuleEnabled } from '#core/api/modules.ts';
  import type { SetupStepProps } from '#core/shell/setupSteps.ts';
  import { onMount } from 'svelte';
  import { CircleCheck, Server, ServerOff } from '@lucide/svelte';
  import ConnectionForm from '../components/ConnectionForm.svelte';
  import { loadConnection, testConnection } from '../lib/connection';

  /**
   * Der Schritt „Libre Workspace" in der Einrichtung: mit oder ohne.
   *
   * Ohne: dieses Modul schaltet sich ab - die App „Server" verschwindet, bis
   * jemand sie unter Einstellungen → Module wieder einschaltet. Mit: die
   * Verbindung eintragen und prüfen, oder später einrichten. Hat der Installer sie schon
   * eingetragen (setup-modulstack) und sie antwortet, ist „Mit“ gewählt und bestätigt.
   */
  let { next, back }: SetupStepProps = $props();

  let choice = $state<'with' | 'without' | null>(null);
  let connected = $state(false);
  let busy = $state(false);
  /** Schon verbunden, als der Schritt aufging - dann nur die Bestätigung, das Formular auf Wunsch. */
  let found = $state(false);
  let portal = $state('');
  let editing = $state(false);

  onMount(async () => {
    try {
      const result = await testConnection();
      if (!result.ok) return;
      found = connected = true;
      choice = 'with';
      portal = (await loadConnection()).portal_url;
    } catch {
      // Keine Verbindung oder kein Recht - dann wie bisher wählen.
    }
  });

  async function confirm() {
    if (choice === 'without') {
      busy = true;
      try {
        await setModuleEnabled('libreworkspace', false);
      } catch (e) {
        toast.error(t('libreworkspace.disableFailed'), {
          description: e instanceof Error ? e.message : String(e)
        });
        busy = false;
        return;
      }
    }
    next();
  }

  const OPTIONS = [
    { id: 'with', icon: Server, title: 'libreworkspace.setup.with', text: 'libreworkspace.setup.withText' },
    { id: 'without', icon: ServerOff, title: 'libreworkspace.setup.without', text: 'libreworkspace.setup.withoutText' }
  ] as const;
</script>

<div class="space-y-4">
  <p class="text-sm text-muted-foreground">{t('libreworkspace.setup.question')}</p>
  <div class="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label={t('libreworkspace.setup.title')}>
    {#each OPTIONS as option (option.id)}
      {@const chosen = choice === option.id}
      <button
        type="button"
        role="radio"
        aria-checked={chosen}
        class="flex items-start gap-3 rounded-lg border bg-card p-4 text-left transition-colors {chosen
          ? 'border-primary bg-primary/10'
          : 'hover:bg-accent'}"
        onclick={() => (choice = option.id)}
      >
        <option.icon class="mt-0.5 size-5 shrink-0 {chosen ? 'text-primary' : 'text-muted-foreground'}" />
        <span class="space-y-0.5">
          <span class="block text-sm font-medium">{t(option.title)}</span>
          <span class="block text-sm text-muted-foreground">{t(option.text)}</span>
        </span>
      </button>
    {/each}
  </div>

  {#if choice === 'with' && found && !editing}
    <div class="flex flex-wrap items-center gap-3 rounded-lg border bg-card p-4 sm:p-5">
      <CircleCheck class="size-5 shrink-0 text-success" />
      <p class="min-w-0 flex-1 text-sm">
        {t('libreworkspace.setup.found')}{#if portal}<span class="block truncate text-muted-foreground">{portal}</span>{/if}
      </p>
      <Button variant="outline" size="sm" onclick={() => (editing = true)}>{t('libreworkspace.setup.change')}</Button>
    </div>
  {:else if choice === 'with'}
    <div class="rounded-lg border bg-card p-4 sm:p-5">
      <ConnectionForm onconnected={() => (connected = true)} />
    </div>
  {/if}

  <div class="flex justify-between gap-2">
    <Button variant="ghost" onclick={back}>{t('common.back')}</Button>
    <div class="flex gap-2">
      {#if choice === 'with' && !connected}
        <Button variant="ghost" onclick={next}>{t('libreworkspace.setup.later')}</Button>
      {/if}
      <Button disabled={!choice || busy || (choice === 'with' && !connected)} onclick={confirm}>
        {t('common.next')}
      </Button>
    </div>
  </div>
</div>
