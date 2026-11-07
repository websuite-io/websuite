<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { getTask, type TaskDetail } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { Badge } from '#core/design/ui/badge/index.ts';
	import TaskCancelButton from '#modules/libreworkspace/frontend/ws/components/TaskCancelButton.svelte';
	import { Button } from '#core/design/ui/button/index.ts';
	import { openTaskCenter } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

	interface Props {
		taskId: string;
		/** Called once the task reached 'completed'. */
		onFinished?: (task: TaskDetail) => void;
	}

	let { taskId, onFinished }: Props = $props();

	const POLL_MS = 2000;

	let task = $state<TaskDetail | null>(null);
	let error = $state<string | null>(null);

	const STATUS_LABEL: Record<string, string> = {
		queued: 'libreworkspace.ws.progress.waiting',
		running: 'libreworkspace.ws.tasks.running',
		completed: 'libreworkspace.ws.progress.done'
	};

	/**
	 * A self-rescheduling timeout rather than an interval, so a slow response
	 * cannot queue further requests behind it. Restarts whenever the id changes.
	 */
	$effect(() => {
		const id = taskId;
		let stopped = false;
		let timer: ReturnType<typeof setTimeout>;

		const tick = async () => {
			try {
				const next = await getTask(id);
				if (stopped) return;
				task = next;
				error = null;
				if (next.status === 'completed') {
					onFinished?.(next);
					return;
				}
			} catch (e) {
				if (stopped) return;
				error = e instanceof Error ? t(e.message) : String(e);
			}
			timer = setTimeout(tick, POLL_MS);
		};

		void tick();
		return () => {
			stopped = true;
			clearTimeout(timer);
		};
	});
</script>

<div class="bg-muted/40 rounded-md border p-3">
	<div class="flex items-center gap-2">
		<Badge
			variant={task?.status === 'completed'
				? task.success
					? 'secondary'
					: 'destructive'
				: 'outline'}
		>
			{task?.cancelled
				? t('libreworkspace.ws.tasks.cancelled')
				: task
					? (STATUS_LABEL[task.status] ? t(STATUS_LABEL[task.status]) : task.status)
					: t('libreworkspace.ws.progress.waiting')}
		</Badge>
		{#if task?.status === 'completed'}
			<span class="text-muted-foreground text-xs">
				{t('libreworkspace.ws.progress.exitCode', { code: task.exit_code ?? '?' })}{task.duration
					? ` · ${task.duration}`
					: ''}

			</span>
		{/if}
		<span class="ml-auto inline-flex items-center gap-1">
			{#if task?.status !== 'completed'}
				<TaskCancelButton {taskId} />
			{/if}
			<Button variant="ghost" size="sm" onclick={() => openTaskCenter(taskId)}>
				{t('libreworkspace.ui.imTaskCenter')}
			</Button>
		</span>
	</div>

	{#if error}
		<p class="text-destructive mt-2 text-xs">{error}</p>
	{/if}

	{#if task?.log}
		<pre
			class="text-muted-foreground mt-2 max-h-56 overflow-auto rounded bg-black/5 p-2 font-mono text-[11px] leading-[18px] whitespace-pre-wrap dark:bg-white/5">{task.log}</pre>
	{:else}
		<p class="text-muted-foreground mt-2 text-xs">
			{t('libreworkspace.ui.dieAufgabeWurdeEingereihtDer')}
		</p>
	{/if}
</div>
