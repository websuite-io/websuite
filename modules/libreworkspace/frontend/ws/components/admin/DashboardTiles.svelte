<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { Pencil, Plus, Trash2 } from '@lucide/svelte';
	import { onMount } from 'svelte';

	import { getCards, type Card } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import DataList from '#modules/libreworkspace/frontend/ws/components/admin/DataList.svelte';
	import TileDeleteDialog from '#modules/libreworkspace/frontend/ws/components/TileDeleteDialog.svelte';
	import TileDialog from '#modules/libreworkspace/frontend/ws/components/TileDialog.svelte';
	import { Badge } from '#core/design/ui/badge/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';

	let cards = $state<Card[]>([]);
	let canManage = $state(false);
	let loading = $state(true);
	let error = $state<string | null>(null);

	// Same dialogs the portal uses on right-click, so both places stay identical.
	let dialogCard = $state<Card | null>(null);
	let dialogOpen = $state(false);
	let pendingDelete = $state<Card | null>(null);

	async function load() {
		try {
			// include_hidden, otherwise a deactivated tile could never be switched
			// back on from here.
			const data = await getCards(true);
			cards = data.cards;
			canManage = data.can_add;
			error = null;
		} catch (e) {
			error = e instanceof Error ? t(e.message) : String(e);
		} finally {
			loading = false;
		}
	}

	onMount(load);

	function openCreate() {
		dialogCard = null;
		dialogOpen = true;
	}

	function openEdit(card: Card) {
		dialogCard = card;
		dialogOpen = true;
	}

	async function onSaved() {
		dialogOpen = false;
		await load();
	}

	async function onDeleted() {
		pendingDelete = null;
		await load();
	}
</script>

<DataList
	items={cards}
	{loading}
	{error}
	unit={t('libreworkspace.ws.unit.tiles')}
	placeholder={t('libreworkspace.ui.kachelnDurchsuchen')}
	key={(card) => card.id}
	searchText={(card) => `${card.title} ${card.description} ${card.link} ${card.groups}`}
>
	{#snippet actions()}
		{#if canManage}
			<Button variant="outline" size="sm" onclick={openCreate}>
				<Plus />
				{t('libreworkspace.ui.kachelHinzufuegen')}
			</Button>
		{/if}
	{/snippet}

	{#snippet row(card)}
		<div class="min-w-0 flex-1">
			<div class="flex items-center gap-2">
				<span class="font-medium {card.is_active ? '' : 'opacity-60'}">{card.title}</span>
				{#if card.is_system}<Badge variant="secondary">{t('libreworkspace.ws.tile.system')}</Badge>{/if}
				{#if !card.is_active}<Badge variant="outline">{t('libreworkspace.ws.tile.hidden')}</Badge>{/if}
				{#if card.groups}<Badge variant="outline">{card.groups}</Badge>{/if}
			</div>
			{#if card.description}
				<p class="text-muted-foreground truncate text-sm">{card.description}</p>
			{/if}
			<p class="text-muted-foreground/70 truncate text-xs">{card.link}</p>
		</div>

		{#if canManage}
			<div class="flex shrink-0 gap-2">
				<Button variant="outline" size="sm" onclick={() => openEdit(card)}>
					<Pencil />
					{t('libreworkspace.ws.edit')}
				</Button>
				<Button
					variant="ghost"
					size="sm"
					class="text-destructive"
					aria-label={card.is_system ? t('libreworkspace.ws.tile.hide') : t('common.delete')}

					onclick={() => (pendingDelete = card)}
				>
					<Trash2 />
				</Button>
			</div>
		{/if}
	{/snippet}
</DataList>

{#if dialogOpen}
	<!-- Keyed so switching between tiles rebuilds the form. -->
	{#key dialogCard?.id ?? 'new'}
		<TileDialog card={dialogCard} onClose={() => (dialogOpen = false)} {onSaved} />
	{/key}
{/if}

{#if pendingDelete}
	<TileDeleteDialog
		card={pendingDelete}
		onClose={() => (pendingDelete = null)}
		onDone={onDeleted}
	/>
{/if}
