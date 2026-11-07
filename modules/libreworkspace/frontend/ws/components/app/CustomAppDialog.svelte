<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
	import { Container, GitBranch } from '@lucide/svelte';

	import { ApiError, createCustomApp, type CustomAppSpec } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Checkbox } from '#core/design/ui/checkbox/index.ts';
	import {
		Collapsible,
		CollapsibleContent,
		CollapsibleTrigger
	} from '#core/design/ui/collapsible/index.ts';
	import {
		Dialog,
		DialogContent,
		DialogDescription,
		DialogFooter,
		DialogHeader,
		DialogTitle
	} from '#core/design/ui/dialog/index.ts';
	import { Input } from '#core/design/ui/input/index.ts';
	import { Label } from '#core/design/ui/label/index.ts';

	interface Props {
		onClose: () => void;
		/** The app exists; the caller opens its window so it can be installed. */
		onCreated: (appId: string) => void;
	}

	let { onClose, onCreated }: Props = $props();

	let source = $state<'compose' | 'git'>('compose');

	let name = $state('');
	let id = $state('');
	let idTouched = $state(false);
	let description = $state('');

	let compose = $state('services:\n  web:\n    image: nginx\n    restart: unless-stopped\n');

	let gitUrl = $state('');
	let gitRef = $state('');
	let gitPath = $state('docker-compose.yml');
	let gitToken = $state('');

	let expose = $state(false);
	let subdomain = $state('');
	let subdomainTouched = $state(false);
	let port = $state('');

	let ram = $state('');
	let disk = $state('');
	let advanced = $state(false);

	let busy = $state(false);
	let fieldErrors = $state<Record<string, string[]>>({});
	let formError = $state<string | null>(null);

	/** "Meine App" -> "meine-app": the id becomes a directory and a host label. */
	function slug(value: string): string {
		return value
			.toLowerCase()
			.replace(/[äàáâ]/g, 'a')
			.replace(/[öòóô]/g, 'o')
			.replace(/[üùúû]/g, 'u')
			.replace(/ß/g, 'ss')
			.replace(/[^a-z0-9]+/g, '-')
			.replace(/^-+|-+$/g, '')
			.replace(/^[^a-z]+/, '')
			.slice(0, 32);
	}

	// The id and the address label follow the name until the user edits them.
	$effect(() => {
		const derived = slug(name);
		if (!idTouched) id = derived;
		if (!subdomainTouched) subdomain = derived;
	});

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		fieldErrors = {};
		formError = null;

		const spec: CustomAppSpec = {
			id,
			name,
			description,
			source,
			expose,
			ram_mb: Number(ram) || 0,
			disk_mb: Number(disk) || 0
		};
		if (source === 'compose') {
			spec.compose = compose;
		} else {
			spec.git_url = gitUrl.trim();
			spec.git_ref = gitRef.trim();
			spec.git_path = gitPath.trim() || 'docker-compose.yml';
			spec.git_token = gitToken.trim();
		}
		if (expose) {
			spec.subdomain = subdomain.trim();
			spec.port = Number(port) || null;
		}

		try {
			const app = await createCustomApp(spec);
			onCreated(app.id);
		} catch (e) {
			if (e instanceof ApiError) {
				fieldErrors = e.fields ?? {};
				formError = e.fields ? null : t(e.detail ?? e.code);
			} else {
				formError = e instanceof Error ? t(e.message) : String(e);
			}
		} finally {
			busy = false;
		}
	}

	/** Same look as Input; the project ships no textarea component. */
	const TEXTAREA =
		'border-input focus-visible:border-ring focus-visible:ring-ring/50 placeholder:text-muted-foreground ' +
		'w-full rounded-lg border bg-transparent px-2.5 py-1.5 font-mono text-[13px] leading-[20px] ' +
		'transition-colors outline-none focus-visible:ring-3';
</script>

{#snippet fehler(feld: string)}
	{#if fieldErrors[feld]}
		<p class="text-destructive text-sm">{fieldErrors[feld].join(' ')}</p>
	{/if}
{/snippet}

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent class="max-h-[90vh] overflow-y-auto sm:max-w-xl">
		<DialogHeader>
			<DialogTitle>{t('libreworkspace.ui.eigeneApp')}</DialogTitle>
			<DialogDescription>
				{t('libreworkspace.ui.ausEinerDockerComposeYml2')}
			</DialogDescription>
		</DialogHeader>

		<form onsubmit={submit} class="space-y-4">
			<div class="space-y-2">
				<Label for="ca-name">{t('libreworkspace.ws.tile.name')}</Label>
				<Input id="ca-name" bind:value={name} required placeholder={t('libreworkspace.ui.meineApp')} />
				{@render fehler('name')}
			</div>

			<div class="space-y-2">
				<Label for="ca-id">
					{t('libreworkspace.ws.custom.id')}
					<span class="text-muted-foreground font-normal">{t('libreworkspace.ui.ordnerUndSkriptname')}</span>
				</Label>
				<Input
					id="ca-id"
					value={id}
					required
					placeholder="meine-app"
					oninput={(event) => {
						idTouched = true;
						id = event.currentTarget.value;
					}}
				/>
				{@render fehler('id')}
			</div>

			<div class="space-y-2">
				<Label for="ca-desc">
					{t('libreworkspace.ws.tile.description')} <span class="text-muted-foreground font-normal">{t('libreworkspace.ui.optional')}</span>
				</Label>
				<Input id="ca-desc" bind:value={description} />
				{@render fehler('description')}
			</div>

			<div class="space-y-2">
				<Label>{t('libreworkspace.ws.custom.source')}</Label>
				<div class="relative flex gap-1" role="group" aria-label={t('libreworkspace.ui.quelleDerApp')}>
					<SelectionPill />
					<PillButton pressed={source === 'compose'} onclick={() => (source = 'compose')}>
						<Container />
						Docker Compose
					</PillButton>
					<PillButton pressed={source === 'git'} onclick={() => (source = 'git')}>
						<GitBranch />
						Git
					</PillButton>
				</div>
			</div>

			{#if source === 'compose'}
				<div class="space-y-2">
					<Label for="ca-compose">docker-compose.yml</Label>
					<textarea id="ca-compose" class={TEXTAREA} rows="10" bind:value={compose}></textarea>
					<p class="text-muted-foreground text-xs">
						{t('libreworkspace.ui.wirdUnveraendertUebernommenVariablenWie')} <code>${'{'}HOME{'}'}</code> {t('libreworkspace.ui.bleibenStehen')}
					</p>
					{@render fehler('compose')}
				</div>
			{:else}
				<div class="space-y-2">
					<Label for="ca-git-url">Repository</Label>
					<Input
						id="ca-git-url"
						bind:value={gitUrl}
						required
						placeholder="https://github.com/nutzer/projekt.git"
					/>
					{@render fehler('git_url')}
				</div>

				<div class="grid gap-4 sm:grid-cols-2">
					<div class="space-y-2">
						<Label for="ca-git-ref">
							{t('libreworkspace.ws.custom.branch')} <span class="text-muted-foreground font-normal">{t('libreworkspace.ui.optional')}</span>
						</Label>
						<Input id="ca-git-ref" bind:value={gitRef} placeholder="main" />
						{@render fehler('git_ref')}
					</div>
					<div class="space-y-2">
						<Label for="ca-git-path">{t('libreworkspace.ui.composeDateiImRepository')}</Label>
						<Input id="ca-git-path" bind:value={gitPath} />
						{@render fehler('git_path')}
					</div>
				</div>

				<div class="space-y-2">
					<Label for="ca-git-token">
						{t('libreworkspace.ws.custom.token')} <span class="text-muted-foreground font-normal"
							>{t('libreworkspace.ui.nurFuerPrivateRepositorys')}</span
						>
					</Label>
					<Input id="ca-git-token" type="password" autocomplete="off" bind:value={gitToken} />
					<p class="text-muted-foreground text-xs">
						{t('libreworkspace.ui.liegtDanachNurInEiner')}
					</p>
					{@render fehler('git_token')}
				</div>
			{/if}

			<div class="bg-muted/40 space-y-3 rounded-md border p-3">
				<div class="flex items-center gap-2">
					<Checkbox id="ca-expose" bind:checked={expose} />
					<Label for="ca-expose" class="font-normal">{t('libreworkspace.ui.ueberEigeneAdresseErreichbar')}</Label>
				</div>
				{#if expose}
					<div class="grid gap-4 sm:grid-cols-2">
						<div class="space-y-2">
							<Label for="ca-subdomain">{t('libreworkspace.ws.custom.address')}</Label>
							<Input
								id="ca-subdomain"
								value={subdomain}
								placeholder="meine-app"
								oninput={(event) => {
									subdomainTouched = true;
									subdomain = event.currentTarget.value;
								}}
							/>
							{@render fehler('subdomain')}
						</div>
						<div class="space-y-2">
							<Label for="ca-port">{t('libreworkspace.ui.internerPort')}</Label>
							<Input id="ca-port" type="number" bind:value={port} placeholder="8080" />
							{@render fehler('port')}
						</div>
					</div>
				{:else}
					<p class="text-muted-foreground text-xs">
						{t('libreworkspace.ui.ohneAdresseLaufenDieContainer')}
					</p>
				{/if}
			</div>

			<Collapsible open={advanced} onOpenChange={(open) => (advanced = open)}>
				<CollapsibleTrigger class="w-full">
					{#snippet child({ props })}
						<button
							{...props}
							type="button"
							class="hover:bg-accent text-muted-foreground w-full rounded-md px-2 py-1.5 text-left text-sm"
						>
							{t('libreworkspace.ui.bedarfAngebenOptional')}
						</button>
					{/snippet}
				</CollapsibleTrigger>
				<CollapsibleContent>
					<div class="grid gap-4 px-2 pt-3 sm:grid-cols-2">
						<div class="space-y-2">
							<Label for="ca-ram">{t('libreworkspace.ui.arbeitsspeicherInMb')}</Label>
							<Input id="ca-ram" type="number" bind:value={ram} />
							{@render fehler('ram_mb')}
						</div>
						<div class="space-y-2">
							<Label for="ca-disk">{t('libreworkspace.ui.plattenbedarfInMb')}</Label>
							<Input id="ca-disk" type="number" bind:value={disk} />
							{@render fehler('disk_mb')}
						</div>
					</div>
					<p class="text-muted-foreground px-2 pt-2 text-xs">
						{t('libreworkspace.ui.wirdNurInDerApp')}
					</p>
				</CollapsibleContent>
			</Collapsible>

			{#if formError}
				<Alert variant="destructive"><AlertDescription>{formError}</AlertDescription></Alert>
			{/if}

			<DialogFooter>
				<Button type="button" variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
				<Button type="submit" disabled={busy}>
					{busy ? t('libreworkspace.ws.custom.creating') : t('libreworkspace.ws.create')}
				</Button>

			</DialogFooter>
		</form>
	</DialogContent>
</Dialog>
