<!--
  Das Profilbild eines Kontos - oder seine Initialen. Im Menü oben rechts und unter Konto.
-->
<script lang="ts">
  import * as Avatar from '#core/design/ui/avatar/index.ts';

  interface Props {
    user: { avatar?: string | null; first_name?: string; last_name?: string; email?: string; username?: string } | null;
    size?: 'default' | 'sm' | 'lg';
    class?: string;
  }

  let { user, size = 'default', class: className }: Props = $props();

  /** Aus Vor- und Nachname, sonst die ersten zwei Zeichen der Mail oder des Namens. */
  const initials = $derived.by(() => {
    const first = user?.first_name?.trim() ?? '';
    const last = user?.last_name?.trim() ?? '';
    if (first || last) return `${first.charAt(0)}${last.charAt(0)}`.toUpperCase() || first.slice(0, 2).toUpperCase();
    return (user?.email || user?.username || 'U').substring(0, 2).toUpperCase();
  });
</script>

<Avatar.Root {size} class={className}>
  {#if user?.avatar}<Avatar.Image src={user.avatar} alt="" />{/if}
  <Avatar.Fallback class="bg-primary text-primary-foreground">{initials}</Avatar.Fallback>
</Avatar.Root>
