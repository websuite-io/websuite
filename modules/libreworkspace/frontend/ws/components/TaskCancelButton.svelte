<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { ApiError, cancelTask } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

	interface Props {
		taskId: string;
		/** Called after the server accepted the cancellation. */
		onCancelled?: () => void;
	}

	let { taskId, onCancelled }: Props = $props();

	// The server's detail is English; the codes it can answer with are known.
	const MESSAGES: Record<string, string> = {
		task_finished: 'libreworkspace.cancel.finished',
		task_process_not_found: 'libreworkspace.cancel.noProcess',
		not_found: 'libreworkspace.cancel.notFound',
		permission_denied: 'libreworkspace.cancel.denied'
	};

	// Two clicks instead of a dialog: the button sits inside a list row and a
	// small window, where a modal would cover what it is about.
	let asking = $state(false);
	let busy = $state(false);
	let error = $state<string | null>(null);

	async function confirm() {
		busy = true;
		error = null;
		try {
			await cancelTask(taskId);
			asking = false;
			onCancelled?.();
			void taskStore.refresh();
		} catch (e) {
			error = e instanceof ApiError ? (MESSAGES[e.code] ? t(MESSAGES[e.code]) : t(e.detail ?? e.message)) : String(e);
		} finally {
			busy = false;
		}
	}
</script>

<span class="inline-flex items-center gap-1">
	{#if asking}
		<span class="text-muted-foreground text-xs">{t('libreworkspace.ui.wirklichAbbrechen')}</span>
		<Button variant="destructive" size="sm" disabled={busy} onclick={confirm}>
			{busy ? t('libreworkspace.ws.cancel.busy') : t('common.yes')}
		</Button>
		<Button variant="ghost" size="sm" disabled={busy} onclick={() => (asking = false)}>{t('common.no')}</Button>
	{:else}
		<Button variant="ghost" size="sm" onclick={() => (asking = true)}>{t('common.cancel')}</Button>

	{/if}
	{#if error}
		<span class="text-destructive text-xs">{error}</span>
	{/if}
</span>
