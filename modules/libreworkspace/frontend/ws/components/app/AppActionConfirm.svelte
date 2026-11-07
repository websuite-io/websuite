<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { ApiError, runAppAction, type AppAction, type InstallableApp } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { describeShortfall, hardwareWarning, type HardwareWarning } from '#modules/libreworkspace/frontend/ws/hardware.ts';
	import {
		Dialog,
		DialogContent,
		DialogDescription,
		DialogFooter,
		DialogHeader,
		DialogTitle
	} from '#core/design/ui/dialog/index.ts';

	interface Props {
		app: InstallableApp;
		action: AppAction;
		onClose: () => void;
		/** Called with the queued task, so the caller can open the task centre. */
		onStarted: (taskId: string | null) => void;
	}

	let { app, action, onClose, onStarted }: Props = $props();

	const TITLE: Record<AppAction, string> = $derived({
		install: t('libreworkspace.ws.confirm.installTitle', { name: app.name }),
		uninstall: t('libreworkspace.ws.confirm.uninstallTitle', { name: app.name }),
		update: t('libreworkspace.ws.confirm.updateTitle', { name: app.name }),
		rebuild: t('libreworkspace.ws.confirm.rebuildTitle', { name: app.name })
	});

	const CONFIRM: Record<AppAction, string> = {
		install: 'libreworkspace.ws.action.install',
		uninstall: 'libreworkspace.ws.action.uninstall',
		update: 'libreworkspace.ws.action.update',
		rebuild: 'libreworkspace.ws.action.rebuild'
	};

	let busy = $state(false);
	let error = $state<string | null>(null);
	// Set when the server lacks RAM or disk space; the next click overrides it.
	let hardware = $state<HardwareWarning | null>(null);

	async function confirm() {
		busy = true;
		error = null;
		const force = hardware !== null;
		try {
			const result = await runAppAction(app.id, action, force);
			onStarted(result.task?.id ?? null);
		} catch (e) {
			hardware = hardwareWarning(e);
			if (hardware) return;
			// The server reports a refused action as text in `detail`; it names the
			// missing script or the running task and is more use than the code.
			error =
				e instanceof ApiError ? t(e.detail ?? e.code) : e instanceof Error ? t(e.message) : String(e);
		} finally {
			busy = false;
		}
	}
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent class="sm:max-w-md">
		<DialogHeader>
			<DialogTitle>{TITLE[action]}</DialogTitle>
			<DialogDescription>
				{#if action === 'uninstall'}
					{t('libreworkspace.ws.confirm.uninstallText')}
				{:else if action === 'rebuild' && app.custom_app}
					{t('libreworkspace.ws.confirm.rebuildCustomText', { name: app.name })}
				{:else if action === 'rebuild'}
					{t('libreworkspace.ws.confirm.rebuildText', { name: app.name })}
				{:else if action === 'update'}
					{t('libreworkspace.ws.confirm.updateText', { name: app.name })}
				{:else}
					{t('libreworkspace.ws.confirm.installText', { name: app.name })}
				{/if}
			</DialogDescription>
		</DialogHeader>

		<p class="text-muted-foreground text-sm">
			{t('libreworkspace.ui.derVorgangLaeuftImHintergrund')}
		</p>

		{#if hardware}
			<Alert variant="destructive">
				<AlertDescription>
					<p>{t('libreworkspace.ws.confirm.shortfall', { name: app.name })}</p>
					<ul class="mt-1 list-disc pl-5">
						{#each hardware.shortfalls as shortfall (shortfall.kind)}
							<li>{describeShortfall(shortfall, t)}</li>
						{/each}
					</ul>
					<p class="mt-1">
						{hardware.canForce
							? t('libreworkspace.ws.confirm.canForce')
							: t('libreworkspace.ws.confirm.cannotForce')}
					</p>
				</AlertDescription>
			</Alert>
		{/if}

		{#if error}
			<Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>
		{/if}

		<DialogFooter>
			<Button variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
			<Button
				variant={action === 'uninstall' || hardware ? 'destructive' : 'default'}
				disabled={busy || hardware?.canForce === false}
				onclick={confirm}
			>
				{busy
					? t('libreworkspace.ws.confirm.starting')
					: hardware
						? t('libreworkspace.store.installAnyway')
						: t(CONFIRM[action])}

			</Button>
		</DialogFooter>
	</DialogContent>
</Dialog>
