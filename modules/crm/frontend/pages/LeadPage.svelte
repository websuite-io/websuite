<script lang="ts">
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { organizationOfLead } from '../lib/api';

  /**
   * Die alte Lead-Seite (`/crm/lead/<id>`). Seit CRM 0.9 gibt es keine Leads mehr; hier bleibt die
   * Weiterleitung zur Organisation, in der der Lead aufging, damit alte Links und Lesezeichen weiter
   * gehen (der Server kennt die Kennung aus `LeadAlias`).
   */
  let id = $derived(page.params.id ?? '');
  let missing = $state(false);

  $effect(() => {
    const leadId = id;
    if (!leadId) return;
    void (async () => {
      if (!(await requireUser())) return;
      const orgId = await organizationOfLead(leadId);
      if (orgId) goto(`/crm/organisation/${orgId}`, { replaceState: true });
      else missing = true;
    })();
  });
</script>

<PageShell>
  {#if missing}
    <p class="text-muted-foreground">{t('crm.lead.notFound')} <a href="/crm" class="underline">{t('crm.common.toList')}</a></p>
  {:else}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {/if}
</PageShell>
