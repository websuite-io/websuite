<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { untrack } from 'svelte';
	import { toast } from 'svelte-sonner';
	import InfoHint from '#core/design/InfoHint.svelte';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Checkbox } from '#core/design/ui/checkbox/index.ts';
	import {
		Dialog,
		DialogContent,
		DialogFooter,
		DialogHeader,
		DialogTitle
	} from '#core/design/ui/dialog/index.ts';
	import { Input } from '#core/design/ui/input/index.ts';
	import { Label } from '#core/design/ui/label/index.ts';
	import { Switch } from '#core/design/ui/switch/index.ts';
	import {
		ApiError,
		createUser,
		setUserGroups,
		updateUser,
		type DirectoryGroup,
		type DirectoryUser
	} from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import CheckList from './CheckList.svelte';

	/** Benutzer anlegen (`user` leer) oder bearbeiten - samt Gruppen. */
	interface Props {
		user?: DirectoryUser | null;
		groups: DirectoryGroup[];
		onClose: () => void;
		onSaved: () => void;
	}

	let { user = null, groups, onClose, onSaved }: Props = $props();
	const initial = untrack(() => user);
	const editing = initial !== null;

	let username = $state(initial?.username ?? '');
	let password = $state('');
	let firstName = $state(initial?.first_name ?? '');
	let lastName = $state(initial?.last_name ?? '');
	let displayName = $state(initial?.display_name ?? '');
	let mail = $state(initial?.mail ?? '');
	let admin = $state(initial?.admin ?? false);
	let userAdmin = $state(initial?.user_admin ?? false);
	let enabled = $state(initial?.enabled ?? true);
	// Neu: die Standardgruppen vorausgewählt - einmal beim Öffnen, wie das Formular.
	let chosen = $state<string[]>(initial?.groups ?? untrack(() => groups.filter((g) => g.default_group).map((g) => g.cn)));

	let busy = $state(false);
	let fieldErrors = $state<Record<string, string[]>>({});
	let formError = $state<string | null>(null);

	// Administratoren-Gruppen setzt der Schalter „Administrator“, nicht die Liste.
	const options = $derived(
		groups
			.filter((g) => !g.privileged)
			.map((g) => ({ value: g.cn, label: g.cn, hint: g.description }))
	);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		fieldErrors = {};
		formError = null;
		try {
			if (editing && initial) {
				await updateUser(initial.cn, {
					first_name: firstName,
					last_name: lastName,
					display_name: displayName,
					mail,
					admin,
					user_admin: userAdmin,
					enabled
				});
				const before = [...initial.groups].sort().join('\n');
				if ([...chosen].sort().join('\n') !== before) await setUserGroups(initial.cn, chosen);
				toast.success(t('libreworkspace.ws.saved'));
			} else {
				await createUser({
					username: username.trim(),
					password,
					first_name: firstName,
					last_name: lastName,
					mail,
					admin,
					user_admin: userAdmin,
					groups: chosen
				});
				toast.success(t('libreworkspace.ws.users.created'), { description: username.trim() });
			}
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

{#snippet fieldError(name: string)}
	{#if fieldErrors[name]}<p class="text-destructive text-sm">{fieldErrors[name].join(' ')}</p>{/if}
{/snippet}

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent class="max-h-[90vh] overflow-y-auto sm:max-w-lg">
		<DialogHeader>
			<DialogTitle>{editing ? (initial?.display_name || initial?.username) : t('libreworkspace.ui.benutzerAnlegen')}</DialogTitle>
		</DialogHeader>

		<form onsubmit={submit} class="space-y-4">
			{#if !editing}
				<div class="grid gap-4 sm:grid-cols-2">
					<div class="space-y-1.5">
						<Label for="u-name" class="gap-1.5">{t('libreworkspace.ws.users.username')} <InfoHint text={t('libreworkspace.ws.users.usernameHint')} /></Label>
						<Input id="u-name" bind:value={username} required autocomplete="off" />
						{@render fieldError('username')}
					</div>
					<div class="space-y-1.5">
						<Label for="u-pass">{t('libreworkspace.ws.users.password')}</Label>
						<Input id="u-pass" type="password" bind:value={password} required autocomplete="new-password" />
						{@render fieldError('password')}
					</div>
				</div>
			{/if}

			<div class="grid gap-4 sm:grid-cols-2">
				<div class="space-y-1.5">
					<Label for="u-first">{t('libreworkspace.ws.users.firstName')}</Label>
					<Input id="u-first" bind:value={firstName} />
				</div>
				<div class="space-y-1.5">
					<Label for="u-last">{t('libreworkspace.ws.users.lastName')}</Label>
					<Input id="u-last" bind:value={lastName} />
				</div>
			</div>

			{#if editing}
				<div class="space-y-1.5">
					<Label for="u-display">{t('libreworkspace.ws.users.displayName')}</Label>
					<Input id="u-display" bind:value={displayName} />
				</div>
			{/if}

			<div class="space-y-1.5">
				<Label for="u-mail">{t('libreworkspace.ws.users.mail')}</Label>
				<Input id="u-mail" type="email" bind:value={mail} />
				{@render fieldError('mail')}
			</div>

			<div class="space-y-2">
				<label class="flex items-center gap-2 text-sm">
					<Checkbox checked={admin} disabled={initial?.protected} onCheckedChange={(v) => (admin = v === true)} />
					{t('libreworkspace.ws.users.admin')}
					<InfoHint text={t('libreworkspace.ws.users.adminHint')} />
				</label>
				<label class="flex items-center gap-2 text-sm">
					<Checkbox checked={userAdmin} onCheckedChange={(v) => (userAdmin = v === true)} />
					{t('libreworkspace.ws.users.userAdmin')}
					<InfoHint text={t('libreworkspace.ws.users.userAdminHint')} />
				</label>
				{#if editing && !initial?.protected}
					<label class="flex items-center gap-2 text-sm">
						<Switch checked={enabled} onCheckedChange={(v) => (enabled = v)} />
						{t('libreworkspace.ws.users.enabled')}
					</label>
				{/if}
			</div>

			<div class="space-y-1.5">
				<Label>{t('libreworkspace.ui.gruppen')}</Label>
				<CheckList {options} bind:selected={chosen} label={t('libreworkspace.ui.gruppen')} empty={t('libreworkspace.ws.users.noGroups')} />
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
