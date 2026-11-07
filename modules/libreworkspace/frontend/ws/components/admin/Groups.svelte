<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { Pencil, Plus, Trash2 } from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import Hint from '#core/design/Hint.svelte';
	import { Badge } from '#core/design/ui/badge/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
	import {
		deleteGroup,
		getGroups,
		getUsers,
		type DirectoryGroup,
		type DirectoryUser
	} from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import DataList from './DataList.svelte';
	import GroupDialog from './GroupDialog.svelte';

	/**
	 * Gruppen von Libre Workspace - Verwaltung → Gruppen. Die Gruppen des
	 * Systems (Domain Users …) zeigt die Erweiterung gar nicht erst; die der
	 * Administratoren stehen da, ändern sich aber am Benutzer („Administrator“).
	 */

	let groups = $state<DirectoryGroup[]>([]);
	let users = $state<DirectoryUser[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);

	let editing = $state<DirectoryGroup | null>(null);
	let dialogOpen = $state(false);

	async function load() {
		try {
			const [g, u] = await Promise.all([getGroups(), getUsers()]);
			groups = g.groups;
			users = u.users;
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
	async function onSaved() {
		dialogOpen = false;
		await load();
	}

	async function remove(group: DirectoryGroup) {
		const ok = await confirmAction({
			title: t('libreworkspace.groups.deleteTitle', { name: group.cn }),
			description: t('libreworkspace.groups.deleteText'),
			confirmLabel: t('common.delete'),
			destructive: true
		});
		if (!ok) return;
		try {
			await deleteGroup(group.cn);
			toast.success(t('libreworkspace.ws.deleted'), { description: group.cn });
			await load();
		} catch (e) {
			toast.error(t('libreworkspace.notDeleted'), { description: e instanceof Error ? t(e.message) : String(e) });
		}
	}
</script>

<DataList
	items={groups}
	{loading}
	{error}
	unit={t('libreworkspace.ws.unit.groups')}
	placeholder={t('libreworkspace.ui.gruppenDurchsuchen')}
	key={(group) => group.cn}
	searchText={(group) => `${group.cn} ${group.description} ${group.members.join(' ')}`}
>
	{#snippet actions()}
		<Button variant="outline" size="sm" onclick={openCreate}><Plus />{t('libreworkspace.ui.gruppeAnlegen')}</Button>
	{/snippet}

	{#snippet row(group)}
		<div class="min-w-0 flex-1">
			<div class="flex flex-wrap items-center gap-2">
				<span class="font-medium">{group.cn}</span>
				<Badge variant="outline">{t(
						group.members.length === 1
							? 'libreworkspace.ws.groups.membersOne'
							: 'libreworkspace.ws.groups.membersOther',
						{ count: group.members.length }
					)}</Badge>
				{#if group.default_group}<Badge variant="secondary">{t('libreworkspace.ws.groups.defaultBadge')}</Badge>{/if}
			</div>
			{#if group.description}<p class="text-muted-foreground truncate text-xs">{group.description}</p>{/if}
		</div>
		{#if !group.privileged}
			<div class="flex shrink-0 items-center gap-1">
				<Button variant="outline" size="sm" onclick={() => { editing = group; dialogOpen = true; }}><Pencil />{t('libreworkspace.ws.edit')}</Button>
				<Hint text={t('libreworkspace.ui.loeschen')}>

					<Button variant="ghost" size="sm" class="text-destructive" aria-label={t('libreworkspace.ui.loeschen')} onclick={() => remove(group)}><Trash2 /></Button>
				</Hint>
			</div>
		{/if}
	{/snippet}
</DataList>

{#if dialogOpen}
	{#key editing?.cn ?? 'neu'}
		<GroupDialog group={editing} {users} onClose={() => (dialogOpen = false)} {onSaved} />
	{/key}
{/if}
