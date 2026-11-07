<script lang="ts">
  import { Plus } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import ConversationList from './ConversationList.svelte';
  import ConversationSheet from './ConversationSheet.svelte';
  import { loadConversations, type Conversation } from './api';

  /**
   * Beitrag zum Platz `crm.organization`: der Abschnitt „Gespräche“ an der Organisation - die
   * letzten Gespräche, „Gespräch anlegen“ und ein Verweis auf alle. Die Chronik bekommt je Gespräch
   * eine Notiz vom Server; sie erscheint nach dem nächsten Laden der Seite.
   */
  let { organizationId }: { organizationId: string } = $props();

  const SHOWN = 5;
  let items = $state<Conversation[]>([]);
  let total = $state(0);
  let loading = $state(true);
  let creating = $state(false);

  $effect(() => {
    if (organizationId) void load(organizationId);
  });

  async function load(id: string) {
    loading = true;
    try {
      ({ items, total } = await loadConversations({ organization_id: id, limit: SHOWN }));
    } catch (e) {
      toast.error(t('crm.gespraeche.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }
</script>

<section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex items-center justify-between gap-2">
    <h3 class="text-sm font-medium">{t('crm.gespraeche.section', { count: total })}</h3>
    <Hint text={t('crm.gespraeche.create')}>
      <Button size="icon" variant="ghost" onclick={() => (creating = true)} aria-label={t('crm.gespraeche.create')}><Plus size={16} /></Button>
    </Hint>
  </div>
  {#if loading}
    <Skeleton class="h-16 w-full" />
  {:else if items.length === 0}
    <p class="text-sm text-muted-foreground">{t('crm.gespraeche.none')}</p>
  {:else}
    <ConversationList {items} />
    {#if total > SHOWN}
      <a class="text-sm text-primary hover:underline" href="/crm/gespraeche?organisation={organizationId}">{t('crm.gespraeche.showAll', { count: total })}</a>
    {/if}
  {/if}
</section>

<ConversationSheet bind:open={creating} {organizationId} onsaved={() => load(organizationId)} />
