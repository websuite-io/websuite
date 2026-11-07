<script lang="ts">
  import { Send } from '@lucide/svelte';
  import { apiFetch, readJson } from '#core/api/http.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Die Mails einer Organisation - Beitrag zum Platz `crm.organization`. Ohne das Recht „Mails
   * lesen“ (403) erscheint die Karte gar nicht.
   */
  interface Mail {
    id: string;
    direction: 'in' | 'out';
    subject: string;
    from_name: string;
    from_addr: string;
    date: string | null;
    preview: string;
  }

  let { organizationId }: { organizationId: string } = $props();
  let mails = $state<Mail[] | null>(null);

  $effect(() => {
    const id = organizationId;
    mails = null;
    apiFetch(`/api/crm/mail/organizations/${id}/mails`)
      .then(async (response) => {
        const data = await readJson<{ mails: Mail[] }>(response);
        mails = response.ok ? (data?.mails ?? []) : null;
      })
      .catch(() => (mails = null));
  });
</script>

{#if mails}
  <Card>
    <CardHeader>
      <CardTitle>{t('crm.mail.title', { count: mails.length })}</CardTitle>
    </CardHeader>
    <CardContent>
      {#if !mails.length}
        <p class="text-sm text-muted-foreground">{t('crm.mail.none')}</p>
      {:else}
        <ul class="divide-y text-sm">
          {#each mails as mail (mail.id)}
            <li class="relative py-2">
              <div class="flex items-center gap-2">
                {#if mail.direction === 'out'}<Hint text={t('crm.mail.sent')}><Send size={12} class="shrink-0 text-muted-foreground" /></Hint>{/if}
                <a href="/mail/thread/{mail.id}" class="min-w-0 truncate font-medium after:absolute after:inset-0 hover:underline">
                  {mail.subject || t('crm.mail.noSubject')}
                </a>
                <span class="ml-auto shrink-0 text-xs text-muted-foreground">
                  {mail.date ? new Date(mail.date).toLocaleDateString(language.locale) : ''}
                </span>
              </div>
              <p class="truncate text-xs text-muted-foreground">{mail.from_addr} · {mail.preview}</p>
            </li>
          {/each}
        </ul>
      {/if}
    </CardContent>
  </Card>
{/if}
