<script lang="ts">
  import { untrack } from 'svelte';
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { createMailbox, updateMailbox, type Mailbox, type MailboxDraft } from '../api';

  /**
   * Ein Postfach anlegen oder bearbeiten: welche Verbindung (Art „Postfach“ - Server, Zugang und
   * Absender stehen dort), wem es gehört, wer es liest. Die Verbindung lässt sich hier auch anlegen.
   */
  let { open = $bindable(false), mailbox = null, onsaved }: { open?: boolean; mailbox?: Mailbox | null; onsaved: () => void } = $props();

  const CHECKS = ['auto', 'require', 'off'] as const;
  let draft = $state<MailboxDraft>(empty());
  let groupsText = $state('');
  let everyone = $state(true);
  let busy = $state(false);
  let missing = $state(false);

  function empty(): MailboxDraft {
    return { label: '', connection_id: '', company_id: '', all_companies: false, groups: ['*'], folder: 'INBOX', mark_seen: false, sender_check: 'auto', authserv_id: '', max_mb_per_day: 500, active: true };
  }

  $effect(() => {
    if (!open) return;
    const current = mailbox;
    untrack(() => reset(current));
  });

  function reset(mailbox: Mailbox | null) {
    missing = false;
    draft = mailbox
      ? {
          label: mailbox.label,
          connection_id: mailbox.connection_id ?? '',
          company_id: mailbox.company_id ?? '',
          all_companies: !!mailbox.all_companies,
          groups: mailbox.groups ?? [],
          folder: mailbox.folder ?? 'INBOX',
          mark_seen: !!mailbox.mark_seen,
          sender_check: mailbox.sender_check ?? 'auto',
          authserv_id: mailbox.authserv_id ?? '',
          max_mb_per_day: mailbox.max_mb_per_day ?? 500,
          active: mailbox.active
        }
      : empty();
    everyone = draft.groups.includes('*');
    groupsText = draft.groups.filter((g) => g !== '*').join(', ');
  }

  async function save() {
    if (!draft.connection_id) {
      missing = true;
      return;
    }
    busy = true;
    const groups = everyone ? ['*'] : groupsText.split(',').map((g) => g.trim()).filter(Boolean);
    try {
      const body = { ...draft, groups };
      if (mailbox) await updateMailbox(mailbox.id, body);
      else await createMailbox(body);
      toast.success(t('mail.mailboxes.saved'));
      open = false;
      onsaved();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-lg">
    <DialogHeader><DialogTitle>{mailbox ? t('mail.mailboxes.edit') : t('mail.mailboxes.add')}</DialogTitle></DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <ConnectionPicker kind="mail" label={t('mail.mailboxes.connection')} bind:value={draft.connection_id} />
        {#if missing}<p class="text-xs text-destructive">{t('mail.mailboxes.connectionMissing')}</p>{/if}
      </div>
      <div class="space-y-1.5">
        <Label for="mailbox-label">{t('mail.mailboxes.label')}</Label>
        <Input id="mailbox-label" bind:value={draft.label} placeholder={t('mail.mailboxes.labelPlaceholder')} />
      </div>
      <CompanyField bind:value={draft.company_id} id="mailbox-company" />
      <div class="flex items-center justify-between gap-2">
        <Label for="mailbox-all" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.allCompanies')}<InfoHint text={t('mail.mailboxes.allCompanies.hint')} /></Label>
        <Switch id="mailbox-all" bind:checked={draft.all_companies} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="mailbox-everyone" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.everyone')}<InfoHint text={t('mail.mailboxes.everyone.hint')} /></Label>
        <Switch id="mailbox-everyone" bind:checked={everyone} />
      </div>
      {#if !everyone}
        <div class="space-y-1.5">
          <Label for="mailbox-groups" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.groups')}<InfoHint text={t('mail.mailboxes.groups.hint')} /></Label>
          <Input id="mailbox-groups" bind:value={groupsText} placeholder="support, vertrieb" />
        </div>
      {/if}
      <div class="space-y-1.5">
        <Label for="mailbox-folder">{t('mail.mailboxes.folder')}</Label>
        <Input id="mailbox-folder" bind:value={draft.folder} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="mailbox-seen" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.markSeen')}<InfoHint text={t('mail.mailboxes.markSeen.hint')} /></Label>
        <Switch id="mailbox-seen" bind:checked={draft.mark_seen} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="mailbox-check" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.senderCheck')}<InfoHint text={t('mail.mailboxes.senderCheck.hint')} /></Label>
        <Select.Root type="single" bind:value={draft.sender_check}>
          <Select.Trigger id="mailbox-check" class="w-40 shrink-0 sm:w-44">{t(`mail.mailboxes.senderCheck.${draft.sender_check}`)}</Select.Trigger>
          <Select.Content>
            {#each CHECKS as check (check)}
              <Select.Item value={check}>{t(`mail.mailboxes.senderCheck.${check}`)}</Select.Item>
            {/each}
          </Select.Content>
        </Select.Root>
      </div>
      <div class="space-y-1.5">
        <Label for="mailbox-authserv" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.authservId')}<InfoHint text={t('mail.mailboxes.authservId.hint')} /></Label>
        <Input id="mailbox-authserv" bind:value={draft.authserv_id} placeholder="mx.firma.de" autocomplete="off" />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="mailbox-limit" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.maxPerDay')}<InfoHint text={t('mail.mailboxes.maxPerDay.hint')} /></Label>
        <Input id="mailbox-limit" type="number" min="1" max="100000" class="w-40 shrink-0 sm:w-44" bind:value={draft.max_mb_per_day} />
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="mailbox-active" class="inline-flex items-center gap-1.5">{t('mail.mailboxes.active')}<InfoHint text={t('mail.mailboxes.active.hint')} /></Label>
        <Switch id="mailbox-active" bind:checked={draft.active} />
      </div>
    </div>
    <DialogFooter class="gap-2">
      <Button variant="outline" onclick={() => (open = false)}>{t('mail.cancel')}</Button>
      <Button onclick={save} disabled={busy}>{t('mail.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
