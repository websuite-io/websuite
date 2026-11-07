<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
	import { Check, CircleX, Clock } from '@lucide/svelte';
	import { onMount } from 'svelte';

	import { getTask, type TaskDetail, type TaskSummary } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import DataList from '#modules/libreworkspace/frontend/ws/components/admin/DataList.svelte';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Collapsible, CollapsibleContent } from '#core/design/ui/collapsible/index.ts';
	import * as Marker from '#core/design/ui/marker/index.ts';
	import { Spinner } from '#modules/libreworkspace/frontend/ws/components/ui/spinner/index.ts';
	import TaskCancelButton from '#modules/libreworkspace/frontend/ws/components/TaskCancelButton.svelte';
	import { taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

	type Scope = 'all' | 'open' | 'running' | 'done' | 'failed' | 'app';

	const SCOPES: { id: Scope; label: string }[] = [
		{ id: 'all', label: 'libreworkspace.ws.tasks.scopeAll' },
		{ id: 'open', label: 'libreworkspace.ws.tasks.scopeOpen' },
		{ id: 'running', label: 'libreworkspace.ws.tasks.scopeRunning' },
		{ id: 'done', label: 'libreworkspace.ws.tasks.scopeDone' },
		{ id: 'failed', label: 'libreworkspace.ws.tasks.scopeFailed' },
		{ id: 'app', label: 'libreworkspace.ws.tasks.scopeApp' }
	];

	let scope = $state<Scope>('all');

	const STATUS_LABEL: Record<string, string> = {
		queued: 'libreworkspace.ws.tasks.queued',
		running: 'libreworkspace.ws.tasks.running',
		completed: 'libreworkspace.ws.tasks.completed'
	};

	function label(task: TaskSummary): string {
		if (task.status === 'completed') {
			if (task.cancelled) return t('libreworkspace.ws.tasks.cancelled');
			return task.success ? t('libreworkspace.ws.tasks.succeeded') : t('libreworkspace.ws.tasks.failed');
		}
		return t(STATUS_LABEL[task.status]);
	}

	const visible = $derived.by(() => {
		const all = taskStore.tasks;
		switch (scope) {
			case 'open':
				return all.filter((t) => t.status !== 'completed');
			case 'running':
				return all.filter((t) => t.status === 'running');
			case 'done':
				return all.filter((t) => t.status === 'completed' && t.success);
			case 'failed':
				return all.filter((t) => t.status === 'completed' && t.success === false);
			case 'app':
				return all.filter((t) => t.kind === 'app');
			default:
				return all;
		}
	});

	const searchText = (task: TaskSummary) =>
		[task.name, task.app_id, label(task), task.created_at].filter(Boolean).join(' ');

	const time = (value: string | null) => value?.slice(11, 16) ?? '';

	// -- the log of the expanded task ---------------------------------------

	let detail = $state<TaskDetail | null>(null);
	let detailError = $state<string | null>(null);
	let logBox = $state<HTMLPreElement | null>(null);

	/**
	 * Reloads the log while its task is still going. The list poll would only
	 * bring the status, and the log is what tells an installation apart from a
	 * hang.
	 */
	$effect(() => {
		const id = taskStore.selected;
		if (!id) {
			detail = null;
			return;
		}

		let cancelled = false;
		let timer: ReturnType<typeof setTimeout> | undefined;

		const tick = async () => {
			try {
				const next = await getTask(id);
				if (cancelled) return;
				detail = next;
				detailError = null;
				if (next.status !== 'completed') timer = setTimeout(tick, 3000);
			} catch (e) {
				if (!cancelled) detailError = e instanceof Error ? t(e.message) : String(e);
			}
		};
		void tick();

		return () => {
			cancelled = true;
			clearTimeout(timer);
		};
	});

	// Follow the output like a terminal would, but only while it grows.
	$effect(() => {
		const box = logBox;
		if (box && detail?.log) box.scrollTop = box.scrollHeight;
	});

	function toggle(task: TaskSummary) {
		taskStore.selected = taskStore.selected === task.id ? null : task.id;
	}

	onMount(() => {
		void taskStore.refresh();
	});
</script>

{#snippet state(task: TaskSummary)}
	{#if task.status === 'running'}
		<Spinner />
	{:else if task.status === 'queued'}
		<Clock />
	{:else if task.success}
		<Check class="text-foreground" />
	{:else}
		<CircleX class="text-destructive" />
	{/if}
{/snippet}

<div class="flex h-full min-h-0 flex-col">
	<div class="min-h-0 flex-1 overflow-y-auto p-4">
		<DataList
			items={visible}
			loading={taskStore.loading}
			error={taskStore.error}
			unit={t('libreworkspace.ws.unit.tasks')}
			placeholder={t('libreworkspace.ui.aufgabenDurchsuchen')}
			key={(task) => task.id}
			{searchText}
		>
			{#snippet filters()}
				<div class="relative flex flex-wrap gap-1">
					<SelectionPill />
					{#each SCOPES as entry (entry.id)}
						<PillButton pressed={scope === entry.id} onclick={() => (scope = entry.id)}>
							{t(entry.label)}
						</PillButton>
					{/each}
				</div>
			{/snippet}

			{#snippet empty()}
				<p class="text-muted-foreground/70 rounded-lg border border-dashed bg-card p-8 text-center text-sm">
					{scope === 'all'
						? t('libreworkspace.ws.tasks.emptyAll')
						: t('libreworkspace.ws.tasks.emptyScope')}
				</p>
			{/snippet}

			{#snippet row(task)}
				{@const open = taskStore.selected === task.id}
				<Collapsible {open} class="w-full min-w-0">
					<Marker.Root
						role={task.status === 'running' ? 'status' : undefined}
						class="hover:text-foreground transition-colors"
					>
						{#snippet child({ props })}
							<button {...props} type="button" onclick={() => toggle(task)}>
								<Marker.Icon>
									{@render state(task)}
								</Marker.Icon>
								<Marker.Content class="truncate">{task.name}</Marker.Content>
								<span class="ml-auto shrink-0 pl-3 text-xs">
									{label(task)}{task.created_at ? ` · ${time(task.created_at)}` : ''}
								</span>
							</button>
						{/snippet}
					</Marker.Root>

					<CollapsibleContent>
						<Marker.Root variant="separator" class="mt-2">
							<Marker.Content class="text-xs">{t('libreworkspace.ws.tasks.log')}</Marker.Content>
						</Marker.Root>

						{#if task.status !== 'completed'}
							<div class="mt-2 flex justify-end">
								<TaskCancelButton taskId={task.id} />
							</div>
						{/if}

						{#if detailError}
							<p class="text-destructive py-2 text-sm">{detailError}</p>
						{:else if detail?.log}
							<pre
								bind:this={logBox}
								class="bg-muted/50 mt-2 max-h-72 overflow-auto rounded-md p-3 font-mono
								       text-[13px] leading-[22px]">{detail.log}</pre>
						{:else}
							<p class="text-muted-foreground py-2 text-sm">
								{detail ? t('libreworkspace.ws.tasks.noOutput') : t('libreworkspace.ui.wirdGeladen')}
							</p>
						{/if}

						{#if detail?.status === 'completed'}
							<p class="text-muted-foreground mt-2 text-xs">
								{detail.cancelled
									? t('libreworkspace.ws.tasks.doneCancelled')
									: detail.success
										? t('libreworkspace.ws.tasks.doneSuccess')
										: t('libreworkspace.ws.tasks.doneFailed', { code: String(detail.exit_code) })}
								{#if detail.duration}{t('libreworkspace.ws.tasks.duration', { duration: detail.duration })}{/if}

							</p>
						{/if}
					</CollapsibleContent>
				</Collapsible>
			{/snippet}
		</DataList>
	</div>
</div>
