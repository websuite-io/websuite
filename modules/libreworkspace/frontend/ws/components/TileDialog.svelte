<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
	import { AppWindow, Link2 } from '@lucide/svelte';
	import { untrack } from 'svelte';

	import { ApiError, createCardWithIcon, updateCardWithIcon, type Card } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import AppList from '#modules/libreworkspace/frontend/ws/components/admin/AppList.svelte';
	import CustomAppDialog from '#modules/libreworkspace/frontend/ws/components/app/CustomAppDialog.svelte';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Checkbox } from '#core/design/ui/checkbox/index.ts';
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
	import { openApp } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

	interface Props {
		/** Omit to create a new tile, pass a card to edit it. */
		card?: Card | null;
		onClose: () => void;
		onSaved: () => void;
	}

	let { card = null, onClose, onSaved }: Props = $props();

	// The form is seeded from the card once and then owned by the user, so
	// untrack() makes the one-shot read explicit. The caller keys this component
	// on the card id, which is what guarantees a fresh instance per card.
	const initial = untrack(() => card);
	const editing = initial !== null;

	/**
	 * Two ways to put something on the desktop. 'link' is the form below and
	 * creates a tile. 'app' is a finder: it hands the app over to its own window,
	 * where it gets installed -- the tile for it is created server-side once the
	 * installation finished, so there is nothing to submit here.
	 *
	 * Only offered when creating; an existing link tile does not turn into an app.
	 */
	type Kind = 'link' | 'app';
	let kind = $state<Kind>('link');

	let creating = $state(false);

	let title = $state(initial?.title ?? '');
	let link = $state(initial?.link ?? '');
	let description = $state(initial?.description ?? '');
	let groups = $state(initial?.groups ?? '');
	let isActive = $state(initial?.is_active ?? true);
	let disableIframe = $state(initial?.disable_iframe ?? false);
	let iconFile = $state<FileList | undefined>();

	let busy = $state(false);
	let fieldErrors = $state<Record<string, string[]>>({});
	let formError = $state<string | null>(null);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		fieldErrors = {};
		formError = null;

		const form = new FormData();
		form.set('title', title);
		form.set('link', link);
		form.set('description', description);
		if (iconFile?.[0]) form.set('icon', iconFile[0]);
		if (editing) {
			form.set('groups', groups);
			form.set('is_active', String(isActive));
			form.set('disable_iframe', String(disableIframe));
		}

		try {
			if (editing && initial) {
				await updateCardWithIcon(initial.id, form);
			} else {
				await createCardWithIcon(form);
			}
			onSaved();
		} catch (e) {
			if (e instanceof ApiError) {
				fieldErrors = e.fields ?? {};
				formError = e.fields ? null : t(e.detail ?? e.code);
			} else {
				formError = String(e);
			}
		} finally {
			busy = false;
		}
	}
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent
		class="max-h-[90vh] overflow-y-auto {kind === 'app' && !editing
			? 'sm:max-w-2xl'
			: 'sm:max-w-md'}"
	>
		<DialogHeader>
			<DialogTitle>
				{#if editing}
					{t('libreworkspace.ws.tile.editTitle')}
				{:else if kind === 'app'}
					{t('libreworkspace.ws.tile.addAppTitle')}
				{:else}
					{t('libreworkspace.ws.tile.addLinkTitle')}
				{/if}
			</DialogTitle>
			<DialogDescription>
				{#if editing}
					{#if initial?.is_system}
						{t('libreworkspace.ws.tile.systemText')}
					{:else}
						{t('libreworkspace.ws.tile.editText')}
					{/if}
				{:else if kind === 'app'}
					{t('libreworkspace.ws.tile.appText')}
				{:else}
					{t('libreworkspace.ws.tile.linkText')}
				{/if}
			</DialogDescription>
		</DialogHeader>

		{#if !editing}
			<!-- Two buttons rather than a Tabs component: the project has none, and
			     this is the same switch AppList uses for its scopes. -->
			<div class="relative flex gap-1" role="group" aria-label={t('libreworkspace.ui.wasHinzugefuegtWird')}>
				<SelectionPill />
				<PillButton pressed={kind === 'link'} onclick={() => (kind = 'link')}>
					<Link2 />
					{t('libreworkspace.ws.tile.kindLink')}
				</PillButton>
				<PillButton pressed={kind === 'app'} onclick={() => (kind = 'app')}>
					<AppWindow />
					{t('libreworkspace.ws.tile.kindApp')}
				</PillButton>
			</div>
		{/if}

		{#if kind === 'app' && !editing}
			<!-- The list brings its own search, filters and rows; picking one opens
			     the app window and closes this dialog. -->
			<div class="max-h-[60vh] overflow-y-auto pr-1">
				<AppList mode="picker" onOpened={onClose} onCreateCustom={() => (creating = true)} />
			</div>

			<DialogFooter>
				<Button type="button" variant="ghost" onclick={onClose}>{t('common.close')}</Button>
			</DialogFooter>
		{:else}
			<form onsubmit={submit} class="space-y-4">
				<div class="space-y-2">
					<Label for="tile-title">{t('libreworkspace.ws.tile.name')}</Label>
					<Input id="tile-title" bind:value={title} required />
					{#if fieldErrors.title}
						<p class="text-destructive text-sm">{fieldErrors.title.join(' ')}</p>
					{/if}
				</div>

				<div class="space-y-2">
					<Label for="tile-link">URL</Label>
					<Input id="tile-link" bind:value={link} required placeholder="beispiel.de" />
					{#if fieldErrors.link}
						<p class="text-destructive text-sm">{fieldErrors.link.join(' ')}</p>
					{/if}
				</div>

				<div class="space-y-2">
					<Label for="tile-desc">
						{t('libreworkspace.ws.tile.description')} <span class="text-muted-foreground font-normal">{t('libreworkspace.ui.optional')}</span>
					</Label>
					<Input id="tile-desc" bind:value={description} />
				</div>

				<div class="space-y-2">
					<Label for="tile-icon">
						{t('libreworkspace.ws.tile.image')}
						<span class="text-muted-foreground font-normal">
							{editing ? t('libreworkspace.ws.tile.imageKeep') : t('libreworkspace.ui.optional')}
						</span>
					</Label>
					<Input id="tile-icon" type="file" accept="image/*" bind:files={iconFile} />
				</div>

				{#if editing}
					<div class="space-y-2">
						<Label for="tile-groups">
							{t('libreworkspace.ui.sichtbarFuerGruppen')}
							<span class="text-muted-foreground font-normal">{t('libreworkspace.ui.kommagetrenntLeerAlle')}</span>
						</Label>
						<Input id="tile-groups" bind:value={groups} />
					</div>

					<div class="flex items-center gap-2">
						<Checkbox id="tile-active" bind:checked={isActive} />
						<Label for="tile-active" class="font-normal">{t('libreworkspace.ui.kachelAnzeigen')}</Label>
					</div>

					<div class="flex items-center gap-2">
						<Checkbox id="tile-iframe" bind:checked={disableIframe} />
						<Label for="tile-iframe" class="font-normal">{t('libreworkspace.ui.inNeuemTabOeffnen')}</Label>
					</div>
				{/if}

				{#if formError}
					<Alert variant="destructive">
						<AlertDescription>{formError}</AlertDescription>
					</Alert>
				{/if}

				<DialogFooter>
					<Button type="button" variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
					<Button type="submit" disabled={busy}>
						{busy
							? t('libreworkspace.ws.tile.saving')
							: editing
								? t('common.save')
								: t('libreworkspace.ws.tile.add')}

					</Button>
				</DialogFooter>
			</form>
		{/if}
	</DialogContent>
</Dialog>

{#if creating}
	<CustomAppDialog
		onClose={() => (creating = false)}
		onCreated={(appId) => {
			creating = false;
			onClose();
			openApp({ id: appId, installed: false });
		}}
	/>
{/if}
