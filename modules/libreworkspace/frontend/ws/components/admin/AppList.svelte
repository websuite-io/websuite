<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
	import { ChevronRight, Download, Plus, RefreshCw } from '@lucide/svelte';
	import { onMount } from 'svelte';

	import { getApps, type AppsResponse, type InstallableApp } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { appHealth } from '#modules/libreworkspace/frontend/ws/appHealth.svelte.ts';
	import DataList from '#modules/libreworkspace/frontend/ws/components/admin/DataList.svelte';
	import AppHealthBadge from '#modules/libreworkspace/frontend/ws/components/AppHealthBadge.svelte';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Badge } from '#core/design/ui/badge/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { openApp as openAppWindow, openTaskCenter, taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

	interface Props {
		/**
		 * 'installed' lists what actually runs on this machine, 'store' the
		 * templates available for installation, 'picker' is the same list inside
		 * the desktop's add dialog. All three read the same endpoint -- only the
		 * store pays for the repository catalogue up front, which costs around 18
		 * seconds cold.
		 */
		mode: 'installed' | 'store' | 'picker';
		/** picker: the dialog has to close once a window is in front of it. */
		onOpened?: () => void;
		/** Offers the "eigene App" entry above the list. */
		onCreateCustom?: () => void;
	}

	let { mode, onOpened, onCreateCustom }: Props = $props();

	let data = $state<AppsResponse | null>(null);
	let loading = $state(true);
	let loadingCatalog = $state(false);
	let error = $state<string | null>(null);

	type Scope = 'all' | 'module' | 'addon' | 'available';
	let scope = $state<Scope>('all');

	const SCOPES: { id: Scope; label: string }[] = $derived(
		mode === 'installed'
			? [
					{ id: 'all', label: t('libreworkspace.ws.tasks.scopeAll') },
					{ id: 'module', label: t('libreworkspace.ws.apps.scopeModules') },
					{ id: 'addon', label: t('libreworkspace.ws.apps.scopeAddons') }
				]
			: [
					{ id: 'all', label: t('libreworkspace.ws.tasks.scopeAll') },
					{ id: 'available', label: t('libreworkspace.apps.available') },
					{ id: 'module', label: t('libreworkspace.ws.apps.scopeModules') },
					{ id: 'addon', label: t('libreworkspace.ws.apps.scopeAddons') }
				]
	);

	const apps = $derived.by(() => {
		// The store deliberately keeps installed templates in the list, marked as
		// such: they stay installable again once instances exist, and hiding them
		// would only lose the overview of what the catalogue offers.
		let all = data?.apps ?? [];
		if (mode === 'installed') all = all.filter((a) => a.installed);

		switch (scope) {
			case 'module':
				return all.filter((a) => a.source === 'module');
			case 'addon':
				return all.filter((a) => a.source === 'addon');
			case 'available':
				return all.filter((a) => !a.installed);
			default:
				return all;
		}
	});

	/**
	 * While an action is queued the list has to catch up on its own: the task
	 * runs in the app's own window, which cannot reach into this one.
	 */
	$effect(() => appHealth.watch());

	$effect(() => {
		if (!apps.some((app) => app.busy)) return;
		const timer = setInterval(() => void load(), 10000);
		return () => clearInterval(timer);
	});

	async function load(withCatalog = false) {
		if (withCatalog) loadingCatalog = true;
		else loading = true;
		try {
			data = await getApps(withCatalog);
			error = null;
		} catch (e) {
			error = e instanceof Error ? t(e.message) : String(e);
		} finally {
			loading = false;
			loadingCatalog = false;
		}
	}

	onMount(async () => {
		await load();
		if (data?.can_manage) taskStore.enable(true);
		// Installed apps are known without the catalogue, so only the store pays
		// for it -- and then only after the local modules are already on screen.
		// The picker sits in a dialog and has to feel instant, so there it waits
		// for the button.
		if (mode === 'store' && data && !data.catalog_loaded) await load(true);
	});

	/**
	 * Everything about an app happens in one window: installing, uninstalling,
	 * settings, files. An app that is not installed yet only needs room for its
	 * description and the install button.
	 */
	function openApp(app: InstallableApp) {
		openAppWindow(app);
		onOpened?.();
	}

	/** The task centre is a window too, so it has to get out from behind the dialog. */
	function showTasks() {
		openTaskCenter();
		onOpened?.();
	}

	function size(app: InstallableApp): string {
		const parts: string[] = [];
		if (app.ram_mb)
			parts.push(t('libreworkspace.ws.app.sizeRam', { size: (app.ram_mb / 1000).toLocaleString('de-DE') }));
		if (app.disk_mb)
			parts.push(t('libreworkspace.ws.app.sizeDisk', { size: (app.disk_mb / 1000).toLocaleString('de-DE') }));
		return parts.join(' · ');
	}

	function host(url: string): string {
		try {
			return new URL(url).host;
		} catch {
			return url;
		}
	}

	const searchText = (app: InstallableApp) =>
		[app.name, app.id, app.description, app.author, app.source].join(' ');
</script>

{#if mode !== 'installed' && data?.catalog_error}
	<Alert class="mb-4">
		<AlertDescription>
			{t('libreworkspace.ws.apps.catalogError', { error: data.catalog_error })}
		</AlertDescription>
	</Alert>
{/if}

<DataList
	items={apps}
	{loading}
	{error}
	unit={mode === 'store' ? t('libreworkspace.ws.unit.templates') : t('libreworkspace.ws.unit.apps')}
	placeholder={mode === 'store' ? t('libreworkspace.ws.apps.searchTemplates') : t('libreworkspace.ws.apps.searchApps')}
	key={(app) => app.id}
	{searchText}
>
	{#snippet filters()}
		<div class="relative flex flex-wrap gap-1">
			<SelectionPill />
			{#each SCOPES as entry (entry.id)}
				<PillButton pressed={scope === entry.id} onclick={() => (scope = entry.id)}>
					{entry.label}
				</PillButton>
			{/each}
		</div>
	{/snippet}

	{#snippet actions()}
		{#if loadingCatalog}
			<span class="text-muted-foreground/70 text-xs">{t('libreworkspace.ui.katalogWirdGeladen')}</span>
		{/if}
		<Button
			variant="ghost"
			size="sm"
			disabled={loadingCatalog}
			onclick={() => load(mode !== 'installed')}
		>
			{#if mode === 'picker' && data && !data.catalog_loaded}
				<Download />
				{t('libreworkspace.server.loadCatalog')}
			{:else}
				<RefreshCw />
				{t('libreworkspace.ws.apps.reload')}
			{/if}
		</Button>
	{/snippet}

	{#snippet lead()}
		{#if onCreateCustom && mode !== 'installed' && data?.can_manage}
			<!-- Above the list rather than in it: searching must not hide the way
			     to add something that is not in the catalogue. -->
			<button
				type="button"
				class="hover:bg-accent/40 flex w-full items-center gap-3 rounded-lg border border-dashed px-4 py-3 text-left"
				onclick={onCreateCustom}
			>
				<Plus class="text-muted-foreground size-4 shrink-0" />
				<span class="min-w-0 flex-1">
					<span class="block font-medium">{t('libreworkspace.ui.eigeneApp')}</span>
					<span class="text-muted-foreground block text-sm">
						{t('libreworkspace.ui.ausEinerDockerComposeYml')}
					</span>
				</span>
				<ChevronRight class="text-muted-foreground size-4 shrink-0" />
			</button>
		{/if}
	{/snippet}

	{#snippet empty()}
		<p class="text-muted-foreground/70 rounded-lg border border-dashed bg-card p-8 text-center text-sm">
			{#if mode === 'installed'}
				{t('libreworkspace.ws.apps.emptyInstalled')}
			{:else if mode === 'picker'}
				{t('libreworkspace.ws.apps.emptyPicker')}
			{:else}
				{t('libreworkspace.ws.apps.emptyStore')}
			{/if}
		</p>
	{/snippet}

	{#snippet row(app)}
		<!-- The whole row opens the app window; there is exactly one place where
		     an app is installed, configured and inspected. -->
		<button
			type="button"
			class="hover:bg-accent/40 -mx-2 flex min-w-0 flex-1 items-center gap-4 rounded-md px-2 py-1 text-left"
			disabled={!data?.can_manage}
			onclick={() => openApp(app)}
		>
			<div class="min-w-0 flex-1">
				<div class="flex items-center gap-2">
					<span class="font-medium">{app.name}</span>
					<Badge variant={app.source === 'module' ? 'secondary' : 'outline'}>
						{app.source === 'module'
							? t('libreworkspace.ws.app.sourceModule')
							: t('libreworkspace.ws.app.sourceAddon')}
					</Badge>
					{#if app.installed}
						<Badge>{t('libreworkspace.ws.app.installed')}</Badge>
						<AppHealthBadge health={appHealth.of(app.id)} />
					{/if}
					{#if app.has_portal}
						<Badge variant="outline">{t('libreworkspace.ws.apps.hasSettings')}</Badge>
					{/if}
					{#if !app.busy && app.last_task && !app.last_task.success}
						<Badge variant="destructive">{t('libreworkspace.ws.tasks.failed')}</Badge>
					{/if}
					{#if app.busy}
						<Badge variant="secondary">{t('libreworkspace.ws.app.busy')}</Badge>

					{/if}
				</div>
				{#if app.description}
					<p class="text-muted-foreground truncate text-sm">{app.description}</p>
				{/if}
				<p class="text-muted-foreground/70 flex flex-wrap items-center gap-x-2 text-xs">
					{#if app.author}<span>{app.author}</span>{/if}
					{#if app.homepage}<span>{host(app.homepage)}</span>{/if}
					{#if size(app)}<span>{size(app)}</span>{/if}
					{#if app.version}<span>v{app.version}</span>{/if}
				</p>
			</div>
			{#if data?.can_manage}
				<ChevronRight class="text-muted-foreground size-4 shrink-0" />
			{/if}
		</button>

		{#if app.busy}
			<Button variant="ghost" size="sm" class="shrink-0" onclick={showTasks}>Task Center</Button>
		{/if}
	{/snippet}
</DataList>
