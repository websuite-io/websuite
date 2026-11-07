<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { KeyRound, Pencil, Plus, Trash2 } from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import Hint from '#core/design/Hint.svelte';
	import { Badge } from '#core/design/ui/badge/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
	import {
		deleteUser,
		getGroups,
		getUsers,
		type DirectoryGroup,
		type DirectoryUser
	} from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import DataList from './DataList.svelte';
	import PasswordDialog from './PasswordDialog.svelte';
	import UserDialog from './UserDialog.svelte';

	/**
	 * Benutzer von Libre Workspace (Samba AD) - Verwaltung → Benutzer. Was hier
	 * angelegt wird, kommt über die Signale von Libre Workspace auch in die Apps
	 * (Nextcloud …), genau wie aus dem alten Portal.
	 */

	let users = $state<DirectoryUser[]>([]);
	let groups = $state<DirectoryGroup[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);

	let editing = $state<DirectoryUser | null>(null);
	let dialogOpen = $state(false);
	let passwordFor = $state<DirectoryUser | null>(null);

	async function load() {
		try {
			const [u, g] = await Promise.all([getUsers(), getGroups()]);
			users = u.users;
			groups = g.groups;
			error = null;
		} catch (e) {
			error = e instanceof Error ? t(e.message) : String(e);
		} finally {
			loading = false;
		}
	}
	onMount(load);

	function openCreate() {
		editing = null;
		dialogOpen = true;
	}
	function openEdit(user: DirectoryUser) {
		editing = user;
		dialogOpen = true;
	}
	async function onSaved() {
		dialogOpen = false;
		await load();
	}

	async function remove(user: DirectoryUser) {
		const ok = await confirmAction({
			title: t('libreworkspace.users.deleteTitle', { name: user.display_name || user.username }),
			description: t('libreworkspace.ws.users.deleteText'),
			confirmLabel: t('common.delete'),
			destructive: true
		});
		if (!ok) return;
		try {
			await deleteUser(user.cn);
			toast.success(t('libreworkspace.ws.deleted'), { description: user.username });
			await load();
		} catch (e) {
			toast.error(t('libreworkspace.notDeleted'), { description: e instanceof Error ? t(e.message) : String(e) });
		}
	}
</script>

<DataList
	items={users}
	{loading}
	{error}
	unit={t('libreworkspace.ws.unit.users')}
	placeholder={t('libreworkspace.ui.benutzerDurchsuchen')}
	key={(user) => user.cn}
	searchText={(user) => `${user.username} ${user.display_name} ${user.mail} ${user.groups.join(' ')}`}
>
	{#snippet actions()}
		<Button variant="outline" size="sm" onclick={openCreate}><Plus />{t('libreworkspace.ui.benutzerAnlegen')}</Button>
	{/snippet}

	{#snippet row(user)}
		<div class="min-w-0 flex-1">
			<div class="flex flex-wrap items-center gap-2">
				<span class="font-medium {user.enabled ? '' : 'opacity-60'}">{user.display_name || user.username}</span>
				{#if user.admin}<Badge variant="secondary">{t('libreworkspace.ws.users.admin')}</Badge>{/if}
				{#if !user.enabled}<Badge variant="outline">{t('libreworkspace.ws.users.disabled')}</Badge>{/if}
				{#each user.groups as group (group)}<Badge variant="outline">{group}</Badge>{/each}
			</div>
			<p class="text-muted-foreground truncate text-xs">
				{user.username}{#if user.mail} · {user.mail}{/if}
			</p>
		</div>
		<div class="flex shrink-0 items-center gap-1">
			<Button variant="outline" size="sm" onclick={() => openEdit(user)}><Pencil />{t('libreworkspace.ws.edit')}</Button>
			{#if !user.protected}
				<Hint text={t('libreworkspace.ui.neuesPasswort')}>
					<Button variant="ghost" size="sm" aria-label={t('libreworkspace.ui.neuesPasswort')} onclick={() => (passwordFor = user)}><KeyRound /></Button>
				</Hint>
				<Hint text={t('libreworkspace.ui.loeschen')}>

					<Button variant="ghost" size="sm" class="text-destructive" aria-label={t('libreworkspace.ui.loeschen')} onclick={() => remove(user)}><Trash2 /></Button>
				</Hint>
			{/if}
		</div>
	{/snippet}
</DataList>

{#if dialogOpen}
	{#key editing?.cn ?? 'neu'}
		<UserDialog user={editing} {groups} onClose={() => (dialogOpen = false)} {onSaved} />
	{/key}
{/if}

{#if passwordFor}
	<PasswordDialog user={passwordFor} onClose={() => (passwordFor = null)} />
{/if}
