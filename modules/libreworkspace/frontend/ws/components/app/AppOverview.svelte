<script lang="ts">
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
	import {
		AlertTriangle,
		ArrowUpCircle,
		Download,
		RefreshCw,
		Settings2,
		Trash,
		Trash2
	} from '@lucide/svelte';

	import {
		ApiError,
		applyOverlay,
		deleteApp,
		setAppAutoUpdates,
		type AppAction,
		type AppDetail
	} from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { appHealth } from '#modules/libreworkspace/frontend/ws/appHealth.svelte.ts';
	import AppHealthBadge from '#modules/libreworkspace/frontend/ws/components/AppHealthBadge.svelte';
	import AppActionConfirm from '#modules/libreworkspace/frontend/ws/components/app/AppActionConfirm.svelte';
	import AppTaskProgress from '#modules/libreworkspace/frontend/ws/components/app/AppTaskProgress.svelte';
	import { Alert, AlertDescription } from '#design/ui/alert/index.ts';
	import { Badge } from '#design/ui/badge/index.ts';
	import { Button } from '#design/ui/button/index.ts';
	import { Checkbox } from '#design/ui/checkbox/index.ts';
	import {
		Collapsible,
		CollapsibleContent,
		CollapsibleTrigger
	} from '#design/ui/collapsible/index.ts';
	import { Separator } from '#design/ui/separator/index.ts';

	interface Props {
		app: AppDetail;
		/** The pre-install sections are unfolded. */
		advanced: boolean;
		onAdvanced: (open: boolean) => void;
		onSection: (id: string) => void;
		/** A task this window started; shown with its live log. */
		taskId: string | null;
		onTaskStarted: (taskId: string | null) => void;
		onReload: () => void;
	}

	let { app, advanced, onAdvanced, onSection, taskId, onTaskStarted, onReload }: Props = $props();

	$effect(() => appHealth.watch());

	const ACTION_LABEL: Record<AppAction, string> = {
		install: 'libreworkspace.ws.action.install',
		uninstall: 'libreworkspace.ws.action.uninstall',
		update: 'libreworkspace.ws.action.update',
		rebuild: 'libreworkspace.ws.action.rebuild'
	};

	let autoUpdates = $state<boolean | null>(null);
	let autoUpdatesError = $state<string | null>(null);
	const autoUpdatesValue = $derived(autoUpdates ?? app.automatic_updates);

	async function toggleAutoUpdates(enabled: boolean) {
		autoUpdatesError = null;
		const previous = autoUpdatesValue;
		autoUpdates = enabled;
		try {
			await setAppAutoUpdates(app.id, enabled);
		} catch (e) {
			autoUpdates = previous;
			autoUpdatesError = e instanceof ApiError ? t(e.detail ?? e.code) : String(e);
		}
	}

	let pending = $state<AppAction | null>(null);
	let applying = $state(false);
	let applyError = $state<string | null>(null);

	let confirmingDelete = $state(false);
	let deleting = $state(false);
	let deleteError = $state<string | null>(null);

	async function remove() {
		deleting = true;
		deleteError = null;
		try {
			await deleteApp(app.id);
			confirmingDelete = false;
			onReload();
		} catch (e) {
			deleteError = e instanceof ApiError ? t(e.detail ?? e.code) : String(e);
		} finally {
			deleting = false;
		}
	}

	function size(): string {
		const parts: string[] = [];
		// 2048 MB sind 2 GB, nicht „2,048 GB“ - binär rechnen, eine Nachkommastelle.
		const gb = (mb: number) => (mb / 1024).toLocaleString('de-DE', { maximumFractionDigits: 1 });
		if (app.ram_mb) parts.push(t('libreworkspace.ws.app.sizeRam', { size: gb(app.ram_mb) }));
		if (app.disk_mb) parts.push(t('libreworkspace.ws.app.sizeDisk', { size: gb(app.disk_mb) }));
		return parts.join(' · ');
	}

	async function reapply() {
		applying = true;
		applyError = null;
		try {
			await applyOverlay(app.id);
			onReload();
		} catch (e) {
			applyError = e instanceof ApiError ? t(e.detail ?? e.code) : String(e);
		} finally {
			applying = false;
		}
	}

	/** Where "erweiterte Installation" can take you before anything is installed. */
	const ADVANCED_TARGETS = $derived(
		[
			app.env?.available ? { id: 'settings', label: t('libreworkspace.ws.app.generalSettings') } : null,
			app.has_files ? { id: 'files:module', label: t('libreworkspace.ws.app.scriptFiles') } : null
		].filter((entry) => entry !== null)
	);
</script>

<div class="max-w-2xl space-y-5">
	<div>
		<div class="flex flex-wrap items-center gap-2">
			<h2 class="text-lg font-semibold">{app.name}</h2>
			<Badge variant={app.source === 'module' ? 'secondary' : 'outline'}>
				{app.source === 'module'
					? t('libreworkspace.ws.app.sourceModule')
					: t('libreworkspace.ws.app.sourceAddon')}
			</Badge>
			{#if app.installed}
				<Badge>{t('libreworkspace.ws.app.installed')}</Badge>
				<AppHealthBadge health={appHealth.of(app.id)} />
			{/if}
			{#if app.busy}<Badge variant="secondary">{t('libreworkspace.ws.app.busy')}</Badge>{/if}
			{#if !app.busy && app.last_task && !app.last_task.success}
				<Badge variant="destructive">{t('libreworkspace.ui.letzteAktionFehlgeschlagen')}</Badge>
			{/if}
		</div>
		{#if app.description}
			<p class="text-muted-foreground mt-1 max-w-prose text-sm">{app.description}</p>
		{/if}
		<p class="text-muted-foreground/70 mt-1 flex flex-wrap items-center gap-x-2 text-xs">
			{#if app.author}<span>{app.author}</span>{/if}
			<!-- Die Adresse kommt aus den Daten eines Addons - nur http(s), nie `javascript:` (safeWebUrl). -->
			{#if safeWebUrl(app.homepage)}
				<a
					href={safeWebUrl(app.homepage)}
					target="_blank"
					rel="noopener noreferrer"
					class="hover:text-foreground underline">{app.homepage}</a
				>
			{/if}
			{#if size()}<span>{size()}</span>{/if}
			{#if app.version}<span>v{app.version}</span>{/if}
		</p>
	</div>

	{#if !app.busy && app.last_task && !app.last_task.success}
		<Alert variant="destructive">
			<AlertTriangle class="size-4" />
			<AlertDescription>
				{t(
					app.installed
						? 'libreworkspace.ws.app.lastTaskFailedInstalled'
						: 'libreworkspace.ws.app.lastTaskFailedNotInstalled',
					{ code: app.last_task.exit_code }
				)}
			</AlertDescription>
		</Alert>
	{/if}

	{#if app.manifest_error}
		<Alert variant="destructive">
			<AlertDescription>
				{t('libreworkspace.ws.app.manifestError', { error: app.manifest_error })}
			</AlertDescription>
		</Alert>
	{/if}

	{#if app.overlay.drift.length}
		<!-- The module directory no longer matches what the administrator saved --
		     an apt update replaced the files. Re-applying is deliberate, never
		     automatic: it could undo the module author's own fix. -->
		<Alert>
			<AlertTriangle class="size-4" />
			<AlertDescription>
				<p>
					{t('libreworkspace.ui.dieseDateienWurdenAngepasstLiegen')} <code class="text-xs">{app.overlay.drift.join(', ')}</code>
				</p>
				<Button
					class="mt-2"
					variant="outline"
					size="sm"
					disabled={applying || app.busy}
					onclick={reapply}
				>
					{t('libreworkspace.ui.anpassungenErneutAnwenden')}
				</Button>
				{#if applyError}<p class="text-destructive mt-1 text-xs">{applyError}</p>{/if}
			</AlertDescription>
		</Alert>
	{/if}

	<div class="flex flex-wrap gap-2">
		{#each app.actions as action (action)}
			<!-- These queue privileged shell scripts that run for minutes, so the
			     click only opens a confirmation; the log appears below. -->
			<Button
				variant={action === 'install'
					? 'default'
					: action === 'uninstall'
						? 'destructive'
						: 'outline'}
				disabled={app.busy}
				title={app.busy ? t('libreworkspace.ws.app.alreadyBusy') : undefined}
				onclick={() => (pending = action)}
			>
				{#if action === 'install'}
					<Download />
				{:else if action === 'uninstall'}
					<Trash2 />
				{:else if action === 'update'}
					<ArrowUpCircle />
				{:else}
					<RefreshCw />
				{/if}
				{t(ACTION_LABEL[action])}
			</Button>
		{/each}
	</div>

	{#if app.installed && app.actions.includes('update')}
		<div class="flex items-center gap-2 text-sm">
			<Checkbox
				id="auto-updates-{app.id}"
				checked={autoUpdatesValue}
				onCheckedChange={(value) => toggleAutoUpdates(value === true)}
			/>
			<label for="auto-updates-{app.id}">{t('libreworkspace.ui.nachtsAutomatischAktualisieren')}</label>
			{#if autoUpdatesError}<span class="text-destructive text-xs">{autoUpdatesError}</span>{/if}
		</div>
	{/if}

	{#if taskId}
		<AppTaskProgress {taskId} onFinished={onReload} />
	{/if}

	{#if app.custom_app && !app.installed}
		<!-- Only offered while nothing is installed: deleting the scripts first
		     would strand the containers and the webserver entry. -->
		<div class="border-t pt-4">
			{#if confirmingDelete}
				<p class="text-muted-foreground mb-2 max-w-prose text-sm">
					{t('libreworkspace.ws.app.deleteText', { name: app.name })}
				</p>
				<div class="flex gap-2">
					<Button variant="destructive" size="sm" disabled={deleting} onclick={remove}>
						{deleting ? t('libreworkspace.ws.app.deleting') : t('libreworkspace.ws.app.deleteForever')}
					</Button>
					<Button variant="ghost" size="sm" onclick={() => (confirmingDelete = false)}>
						{t('common.cancel')}

					</Button>
				</div>
			{:else}
				<Button variant="ghost" size="sm" onclick={() => (confirmingDelete = true)}>
					<Trash />
					{t('libreworkspace.ui.appLoeschen')}
				</Button>
			{/if}
			{#if deleteError}<p class="text-destructive mt-1 text-xs">{deleteError}</p>{/if}
		</div>
	{/if}

	{#if !app.installed && ADVANCED_TARGETS.length}
		<Separator />
		<Collapsible open={advanced} onOpenChange={onAdvanced}>
			<CollapsibleTrigger class="w-full">
				{#snippet child({ props })}
					<button
						{...props}
						class="hover:bg-accent flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm font-medium"
					>
						<Settings2 class="size-4" />
						{t('libreworkspace.ui.erweiterteInstallation')}
					</button>
				{/snippet}
			</CollapsibleTrigger>
			<CollapsibleContent>
				<div class="space-y-3 px-2 pt-3">
					<p class="text-muted-foreground max-w-prose text-sm">
						{t('libreworkspace.ui.vorDerInstallationLassenSich')}
					</p>
					<div class="flex flex-wrap gap-2">
						{#each ADVANCED_TARGETS as target (target.id)}
							<Button variant="outline" size="sm" onclick={() => onSection(target.id)}>
								{target.label}
							</Button>
						{/each}
					</div>
				</div>
			</CollapsibleContent>
		</Collapsible>
	{/if}
</div>

{#if pending}
	<AppActionConfirm
		{app}
		action={pending}
		onClose={() => (pending = null)}
		onStarted={(id) => {
			pending = null;
			onTaskStarted(id);
		}}
	/>
{/if}
