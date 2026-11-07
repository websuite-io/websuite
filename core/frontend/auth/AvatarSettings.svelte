<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { removeAvatar, uploadAvatar } from '#core/api/avatar.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import UserAvatar from './UserAvatar.svelte';

  /**
   * Das eigene Profilbild - unter Einstellungen → Konto und auf der Kontoseite des Portals.
   * Ein Bild wählen lädt es gleich hoch; das Menü oben rechts zeigt es sofort.
   */

  let input = $state<HTMLInputElement | null>(null);
  let busy = $state(false);

  function show(avatar: string | null) {
    currentUser.update((user) => (user ? { ...user, avatar } : user));
  }

  async function chosen(event: Event) {
    const file = (event.currentTarget as HTMLInputElement).files?.[0];
    if (!file) return;
    busy = true;
    try {
      show(await uploadAvatar(file));
      toast.success(t('auth.avatar.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
      if (input) input.value = '';
    }
  }

  async function remove() {
    busy = true;
    try {
      show(await removeAvatar());
      toast.success(t('auth.avatar.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('auth.avatar.title')} description={t('auth.avatar.description')}>
  <div class="flex flex-wrap items-center gap-4">
    <UserAvatar user={$currentUser} class="size-16 text-lg" />
    <div class="flex flex-wrap gap-2">
      <input bind:this={input} type="file" accept="image/png,image/jpeg,image/webp" class="hidden" onchange={chosen} />
      <Button variant="outline" disabled={busy} onclick={() => input?.click()}>
        {t($currentUser?.avatar ? 'auth.avatar.change' : 'auth.avatar.choose')}
      </Button>
      {#if $currentUser?.avatar}
        <Button variant="ghost" disabled={busy} onclick={remove}>{t('auth.avatar.remove')}</Button>
      {/if}
    </div>
  </div>
</SettingsSection>
