<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { create } from '../lib/api';
  import type { Activity } from '../types';

  /**
   * Eine Notiz oder E-Mail festhalten, ohne die Seite zu verlassen.
   * Der Eintrag erscheint sofort in der Chronik (`onsaved`).
   *
   * Beim Reiter „E-Mail“ ein Platz für andere (`crm.email.assist`, etwa der Knopf der KI aus der
   * Erweiterung `crm.ki`): sie bekommen den Text und die Organisation und ändern den Text über `setValue`.
   */
  interface Props {
    organizationId: string;
    contactId?: string | null;
    onsaved: (activity: Activity) => void;
  }

  let { organizationId, contactId = null, onsaved }: Props = $props();

  let kind = $state<'note' | 'email'>('note');
  let summary = $state('');
  let notes = $state('');
  let saving = $state(false);

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!notes.trim() && !summary.trim()) return;
    saving = true;
    try {
      const activity = await create<Activity>('crm_activities', {
        organization_id: organizationId,
        contact_id: contactId,
        kind,
        // Gespeichert, nicht angezeigt: der Standardbetreff bleibt deutsch wie die Einträge des Servers.
        summary: summary.trim() || (kind === 'email' ? 'E-Mail' : 'Notiz'),
        notes: notes.trim(),
        occurred_at: new Date().toISOString()
      });
      summary = '';
      notes = '';
      onsaved(activity);
    } catch (e) {
      toast.error(t('crm.common.notSaved', { error: (e as Error).message }));
    } finally {
      saving = false;
    }
  }
</script>

<form class="space-y-2 rounded-md border bg-muted/40 p-3" onsubmit={save}>
  <div class="relative flex gap-1">
    <SelectionPill />
    <PillButton pressed={kind === 'note'} onclick={() => (kind = 'note')}>
      {t('crm.kind.note')}
    </PillButton>
    <PillButton pressed={kind === 'email'} onclick={() => (kind = 'email')}>
      {t('crm.kind.email')}
    </PillButton>
    {#if kind === 'email'}
      <div class="ml-auto flex items-center gap-2">
        <Contributions
          name="crm.email.assist"
          props={{ value: notes, setValue: (text: string) => (notes = text), context: { kind: 'crm.organization', id: organizationId } }}
        />
      </div>
    {/if}
  </div>
  {#if kind === 'email'}
    <Input placeholder={t('crm.composer.subject')} bind:value={summary} />
  {/if}
  <Textarea rows={3} placeholder={kind === 'email' ? t('crm.composer.emailPlaceholder') : t('crm.kind.note')} bind:value={notes} />
  <Button type="submit" size="sm" disabled={saving || (!notes.trim() && !summary.trim())}>
    {saving ? t('crm.common.saving') : t('crm.composer.save')}
  </Button>
</form>
