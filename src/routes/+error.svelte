<script lang="ts">
  import { page } from '$app/state';
  import ErrorPanel from '#core/shell/ErrorPanel.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
</script>

<ErrorPanel
  status={page.status}
  title={page.status === 404 ? t('shell.error.notFound') : t('shell.error.pageFailed')}
  message={page.status === 404 ? page.url.pathname : (page.error?.message ?? '')}
/>
