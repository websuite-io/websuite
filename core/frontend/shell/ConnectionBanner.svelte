<!--
  Ob der Server da ist - als Meldung unten rechts, in derselben Liste wie alle Toasts.

  Vorher ein eigener Kasten an derselben Stelle: er lag über den Toasts und tauschte seine
  Zustände hart aus. Jetzt ist es **ein** Toast mit fester id, den jeder Zustand ersetzt -
  rot, solange die Verbindung fehlt (bleibt stehen); blau beim angekündigten Neustart; grün
  für drei Sekunden, wenn sie wieder steht.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { connection } from './connection.svelte';

  const ID = 'connection';

  onMount(() => connection.start());

  $effect(() => {
    const status = connection.status;
    if (status === 'lost') {
      toast.error(t('shell.connection.lost.title'), {
        id: ID,
        description: t('shell.connection.lost.text'),
        duration: Number.POSITIVE_INFINITY,
        dismissable: false,
        action: { label: t('shell.connection.retry'), onClick: () => connection.retry() }
      });
    } else if (status === 'restarting') {
      toast.loading(t('shell.connection.restarting.title'), {
        id: ID,
        description: t('shell.connection.restarting.text'),
        duration: Number.POSITIVE_INFINITY
      });
    } else if (status === 'restored') {
      toast.success(t('shell.connection.restored'), { id: ID, description: undefined, action: undefined, duration: 3000 });
    } else {
      toast.dismiss(ID);
    }
  });
</script>
