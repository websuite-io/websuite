<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Check, Pencil, Trash2, X } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#design/PageShell.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import * as Select from '#design/ui/select/index.ts';
  import Hint from '#design/Hint.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { changeConversation, deleteConversation, loadModels, type Agent } from '../api';
  import { kiState } from '../session.svelte';
  import ChatPanel from '../components/ChatPanel.svelte';

  /**
   * Die große Ansicht `/ki` und `/ki/<id>`: oben Titel, Modell, Umbenennen, Löschen - darunter der Chat.
   * Eine neue Unterhaltung bekommt nach der ersten Antwort ihre Adresse.
   */
  let { id = null }: { id?: string | null } = $props();

  const session = kiState.large;
  let models = $state<string[]>([]);
  let agents = $state<Agent[]>([]);
  let defaultModel = $state('');
  let editing = $state(false);
  let draft = $state('');

  onMount(async () => {
    if (!(await requireUser())) return;
    await kiState.refreshStatus();
    if (!kiState.status?.ready) return;
    try {
      const found = await loadModels();
      models = found.models;
      agents = found.agents ?? [];
      defaultModel = found.default;
    } catch (error) {
      toast.error(t('ki.models.failed'), { description: (error as Error).message });
    }
  });

  // Nur der Adresse folgen - nicht dem, was die Sitzung selbst gerade lernt.
  $effect(() => {
    const wanted = id;
    untrack(() => {
      editing = false;
      if (wanted) {
        if (wanted !== session.conversationId) void session.open(wanted);
      } else if (session.conversationId && !session.busy) {
        session.reset();
      }
    });
  });

  session.onSaved = (saved) => {
    if (page.url.pathname === '/ki' && saved.conversationId) {
      void goto(`/ki/${saved.conversationId}`, { replace: true, reset: false });
    }
  };

  const shownModel = $derived(session.model || defaultModel);
  // Ein Agent heißt im Menü mit seinem Namen und antwortet ohne Werkzeuge der WebSuite (KI 1.1).
  const shownAgent = $derived(agents.find((agent) => agent.id === shownModel));

  async function rename() {
    const title = draft.trim();
    if (!session.conversationId || !title) return;
    try {
      kiState.renamed(await changeConversation(session.conversationId, { title }));
      editing = false;
    } catch (error) {
      toast.error(t('ki.rename.failed'), { description: (error as Error).message });
    }
  }

  async function remove() {
    const target = session.conversationId;
    if (!target) return;
    const ok = await confirmAction({
      title: t('ki.delete.title'),
      description: t('ki.delete.description'),
      confirmLabel: t('ki.delete.confirm'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteConversation(target);
      kiState.forget(target);
      toast.success(t('ki.delete.done'));
      void goto('/ki');
    } catch (error) {
      toast.error(t('ki.delete.failed'), { description: (error as Error).message });
    }
  }

  async function choose(model: string) {
    try {
      await session.chooseModel(model);
    } catch (error) {
      toast.error(t('ki.models.failed'), { description: (error as Error).message });
    }
  }
</script>

<PageShell>
  {#if kiState.status && !kiState.status.allowed}
    <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">{t('ki.noRight')}</div>
  {:else if kiState.status && !kiState.status.ready}
    <div class="space-y-3 rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">
      <p>{t('ki.notReady')}</p>
      {#if kiState.status.admin}<Button variant="outline" href="/ki/einstellungen">{t('ki.settings.title')}</Button>{/if}
    </div>
  {:else}
    <div class="flex h-[calc(100dvh-11rem)] min-h-96 flex-col gap-4">
      <div class="flex min-h-9 flex-wrap items-center gap-2">
        {#if editing}
          <form
            class="flex min-w-0 basis-full items-center gap-1 sm:flex-1 sm:basis-0"
            onsubmit={(event) => {
              event.preventDefault();
              void rename();
            }}
          >
            <Input bind:value={draft} aria-label={t('ki.rename.label')} class="h-9" maxlength={200} />
            <Hint text={t('ki.rename.save')}>
              <Button type="submit" variant="ghost" size="icon" aria-label={t('ki.rename.save')}><Check /></Button>
            </Hint>
            <Hint text={t('ki.rename.cancel')}>
              <Button variant="ghost" size="icon" onclick={() => (editing = false)} aria-label={t('ki.rename.cancel')}><X /></Button>
            </Hint>
          </form>
        {:else}
          <h2 class="min-w-0 basis-full truncate text-lg font-semibold tracking-tight sm:flex-1 sm:basis-0">{session.title || t('ki.newTitle')}</h2>
        {/if}
        {#if models.length || agents.length}
          <Select.Root type="single" value={shownModel} onValueChange={(value) => value && void choose(value)}>
            <Select.Trigger class="min-w-0 flex-1 sm:w-56 sm:flex-none" aria-label={t('ki.models.label')} disabled={session.busy}>
              <span class="truncate">{shownAgent?.label || shownModel || t('ki.models.label')}</span>
            </Select.Trigger>
            <Select.Content>
              {#if agents.length}
                {#if models.length}
                  <Select.Group>
                    <Select.GroupHeading>{t('ki.models.group')}</Select.GroupHeading>
                    {#each models as model (model)}
                      <Select.Item value={model}>{model}</Select.Item>
                    {/each}
                  </Select.Group>
                {/if}
                <Select.Group>
                  <Select.GroupHeading>{t('ki.agents.group')}</Select.GroupHeading>
                  {#each agents as agent (agent.id)}
                    <Select.Item value={agent.id} label={agent.label}>{agent.label}</Select.Item>
                  {/each}
                </Select.Group>
              {:else}
                {#each models as model (model)}
                  <Select.Item value={model}>{model}</Select.Item>
                {/each}
              {/if}
            </Select.Content>
          </Select.Root>
        {/if}
        {#if session.conversationId && !editing}
          <div class="flex gap-1">
            <Hint text={t('ki.rename.label')}>
              <Button
                variant="ghost"
                size="icon"
                onclick={() => {
                  draft = session.title;
                  editing = true;
                }}
                aria-label={t('ki.rename.label')}
              >
                <Pencil />
              </Button>
            </Hint>
            <Hint text={t('ki.delete.title')}>
              <Button variant="ghost" size="icon" onclick={remove} disabled={session.busy} aria-label={t('ki.delete.title')}>
                <Trash2 />
              </Button>
            </Hint>
          </div>
        {/if}
      </div>
      <div class="min-h-0 flex-1">
        <ChatPanel {session} autofocus tools={!shownAgent} />
      </div>
    </div>
  {/if}
</PageShell>
