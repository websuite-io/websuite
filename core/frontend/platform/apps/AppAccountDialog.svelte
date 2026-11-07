<script lang="ts">
  import { get } from 'svelte/store';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Das erste Konto einer eben installierten App anlegen: E-Mail (vorbelegt mit der eigenen) und
   * Passwort. Mit diesen Daten meldet man sich dort an; `onsubmit` richtet ein und verbindet.
   */
  let {
    open = $bindable(false),
    name,
    onsubmit
  }: {
    open?: boolean;
    name: string;
    onsubmit: (account: { email: string; password: string }) => Promise<void>;
  } = $props();

  let email = $state('');
  let password = $state('');
  let busy = $state(false);

  $effect(() => {
    if (!open) return;
    email = String(get(currentUser)?.email ?? '');
    password = '';
  });

  let valid = $derived(email.includes('@') && password.length >= 8 && /[A-Z]/.test(password) && /\d/.test(password));

  async function submit() {
    busy = true;
    try {
      await onsubmit({ email: email.trim(), password });
      toast.success(t('appTemplates.account.done', { name }));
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
      <div class="flex items-center gap-1.5">
        <DialogTitle>{t('appTemplates.account.title', { name })}</DialogTitle>
        <InfoHint text={t('appTemplates.account.hint', { name })} />
      </div>
    </DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label for="app-account-email">{t('appTemplates.account.email')}</Label>
        <Input id="app-account-email" type="email" autocomplete="email" bind:value={email} />
      </div>
      <div class="space-y-1.5">
        <div class="flex items-center gap-1.5">
          <Label for="app-account-password">{t('appTemplates.account.password')}</Label>
          <InfoHint text={t('appTemplates.account.passwordHint')} />
        </div>
        <Input id="app-account-password" type="password" autocomplete="new-password" bind:value={password} />
      </div>
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button disabled={busy || !valid} onclick={submit}>{t('appTemplates.account.submit')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
