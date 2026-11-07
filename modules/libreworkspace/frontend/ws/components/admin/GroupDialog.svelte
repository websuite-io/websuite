<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { untrack } from 'svelte';
	import { toast } from 'svelte-sonner';
	import InfoHint from '#core/design/InfoHint.svelte';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Checkbox } from '#core/design/ui/checkbox/index.ts';
	import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
	import { Input } from '#core/design/ui/input/index.ts';
	import { Label } from '#core/design/ui/label/index.ts';
	import {
		ApiError,
		createGroup,
		setGroupMembers,
		updateGroup,
		type DirectoryGroup,
		type DirectoryUser
	} from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import CheckList from './CheckList.svelte';

	/** Gruppe anlegen (`group` leer) oder bearbeiten - samt Mitgliedern. */
	interface Props {
		group?: DirectoryGroup | null;
		users: DirectoryUser[];
		onClose: () => void;
		onSaved: () => void;
	}

	let { group = null, users, onClose, onSaved }: Props = $props();
	const initial = untrack(() => group);
	const editing = initial !== null;

	let cn = $state(initial?.cn ?? '');
	let description = $state(initial?.description ?? '');
	let defaultGroup = $state(initial?.default_group ?? false);
	let members = $state<string[]>(initial?.members ?? []);

	let busy = $state(false);
	let fieldErrors = $state<Record<string, string[]>>({});
	let formError = $state<string | null>(null);

	const options = $derived(
		users.map((u) => ({ value: u.cn, label: u.display_name || u.username, hint: u.display_name ? u.username : undefined }))
	);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		fieldErrors = {};
		formError = null;
		try {
			const name = editing && initial ? initial.cn : cn.trim();
			if (editing) await updateGroup(name, { description, default_group: defaultGroup });
			else await createGroup({ cn: name, description, default_group: defaultGroup });
			const before = [...(initial?.members ?? [])].sort().join('\n');
			if ([...members].sort().join('\n') !== before) await setGroupMembers(name, members);
			toast.success(editing ? t('libreworkspace.ws.saved') : t('libreworkspace.ws.groups.created'), { description: name });
			onSaved();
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
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent class="max-h-[90vh] overflow-y-auto sm:max-w-lg">
		<DialogHeader>
			<DialogTitle>{editing ? initial?.cn : t('libreworkspace.ui.gruppeAnlegen')}</DialogTitle>
		</DialogHeader>

		<form onsubmit={submit} class="space-y-4">
			{#if !editing}
				<div class="space-y-1.5">
					<Label for="g-cn" class="gap-1.5">{t('libreworkspace.ws.tile.name')} <InfoHint text={t('libreworkspace.ws.groups.nameHint')} /></Label>
					<Input id="g-cn" bind:value={cn} required autocomplete="off" />
					{#if fieldErrors.cn}<p class="text-destructive text-sm">{fieldErrors.cn.join(' ')}</p>{/if}
				</div>
			{/if}

			<div class="space-y-1.5">
				<Label for="g-desc">{t('libreworkspace.ws.tile.description')}</Label>
				<Input id="g-desc" bind:value={description} />
			</div>

			<label class="flex items-center gap-2 text-sm">
				<Checkbox checked={defaultGroup} onCheckedChange={(v) => (defaultGroup = v === true)} />
				{t('libreworkspace.ws.groups.default')}
				<InfoHint text={t('libreworkspace.ws.groups.defaultHint')} />
			</label>

			<div class="space-y-1.5">
				<Label>{t('libreworkspace.ui.mitglieder')}</Label>
				<CheckList {options} bind:selected={members} label={t('libreworkspace.ui.mitglieder')} empty={t('libreworkspace.ws.groups.noUsers')} />
				{#if fieldErrors.members}<p class="text-destructive text-sm">{fieldErrors.members.join(' ')}</p>{/if}
			</div>

			{#if formError}
				<Alert variant="destructive"><AlertDescription>{formError}</AlertDescription></Alert>
			{/if}

			<DialogFooter>
				<Button type="button" variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
				<Button type="submit" disabled={busy}>
					{busy ? t('libreworkspace.ws.saving') : editing ? t('common.save') : t('libreworkspace.ws.create')}
				</Button>

			</DialogFooter>
		</form>
	</DialogContent>
</Dialog>
