<!--
  Für Administratoren einer Community-Installation: Business hat schon eine neuere Version – höchstens
  einmal je Woche als Meldung unten rechts, mit „Schlüssel eintragen“. Kein Kasten, keine Sperre: die
  Warnung informiert, sie erpresst nicht (docs/roadmap/v1-3/editionen.md, „Warnung ohne Schlüssel“).
  Wann zuletzt gezeigt, merkt sich der Browser (localStorage); fehlt der Speicher, kommt sie eben wieder.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { loadEdition } from '#core/api/edition.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  const KEY = 'modulstack.edition.notice';
  const WEEK = 7 * 24 * 3600 * 1000;

  onMount(async () => {
    if (!$currentUser?.is_staff) return;
    try {
      const last = Number(localStorage.getItem(KEY) || 0);
      if (Date.now() - last < WEEK) return;
    } catch {
      /* ohne Speicher: dann eben zeigen */
    }
    let ahead;
    try {
      ahead = (await loadEdition()).business_ahead;
    } catch {
      return;
    }
    if (!ahead) return;
    try {
      localStorage.setItem(KEY, String(Date.now()));
    } catch {
      /* egal */
    }
    toast.info(t(ahead.security ? 'edition.ahead.toastSecurity' : 'edition.ahead.toast', { version: ahead.version }), {
      id: 'edition-ahead',
      description: t('edition.ahead.forYou', { days: ahead.community_in_days }),
      duration: 12000,
      action: { label: t('edition.ahead.enterKey'), onClick: () => goto('/settings?tab=ueber') }
    });
  });
</script>
