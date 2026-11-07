<script lang="ts" generics="T">
	import { t } from '#core/i18n/i18n.svelte.ts';
	import { Search, X } from '@lucide/svelte';
	import type { Snippet } from 'svelte';

	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Input } from '#core/design/ui/input/index.ts';
	import { filterItems } from '#modules/libreworkspace/frontend/ws/filter.ts';

	interface Props {
		items: T[];
		/** Everything of a row that the search should match against. */
		searchText: (item: T) => string;
		key: (item: T) => string | number;
		row: Snippet<[T]>;
		/** Page-specific controls, shown next to the search field. */
		filters?: Snippet;
		/** Shown at the far right of the toolbar. */
		actions?: Snippet;
		/** Sits directly above the list and survives filtering, unlike a row. */
		lead?: Snippet;
		empty?: Snippet;
		loading?: boolean;
		error?: string | null;
		placeholder?: string;
		/** Noun for the count line, e.g. "Apps" or "Benutzer". */
		unit?: string;
		/** Tighter rows, for narrow panes such as a file sidebar. */
		dense?: boolean;
	}

	let {
		items,
		searchText,
		key,
		row,
		filters,
		actions,
		lead,
		empty,
		loading = false,
		error = null,
		placeholder = t('libreworkspace.ui.suchen'),
		unit = t('libreworkspace.ws.unit.entries'),
		dense = false
	}: Props = $props();

	let query = $state('');

	const visible = $derived(filterItems(items, query, searchText));
</script>

<div class="mb-4 flex flex-wrap items-center gap-2">
	<div class="relative min-w-52 flex-1">
		<Search
			class="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2"
		/>
		<Input bind:value={query} {placeholder} class="pl-8" aria-label={placeholder} />
		{#if query}
			<Button
				variant="ghost"
				size="icon"
				class="absolute top-1/2 right-1 size-7 -translate-y-1/2"
				aria-label={t('libreworkspace.ui.sucheZuruecksetzen')}
				onclick={() => (query = '')}
			>
				<X class="size-3.5" />
			</Button>
		{/if}
	</div>

	{#if filters}{@render filters()}{/if}
	<div class="ml-auto flex items-center gap-2">
		{#if actions}{@render actions()}{/if}
	</div>
</div>

<p class="text-muted-foreground mb-2 text-xs">
	{#if query}
		{t('libreworkspace.ws.list.countFiltered', { shown: visible.length, total: items.length, unit })}
	{:else}
		{t('libreworkspace.ws.list.count', { count: items.length, unit })}
	{/if}
</p>

{#if lead}
	<div class="mb-2">{@render lead()}</div>
{/if}

{#if loading}
	<p class="text-muted-foreground text-sm">{t('libreworkspace.ui.wirdGeladen')}</p>
{:else if error}
	<Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>
{:else if visible.length === 0}
	{#if empty}
		{@render empty()}
	{:else}
		<p class="text-muted-foreground/70 rounded-lg border border-dashed bg-card p-8 text-center text-sm">
			{query ? t('libreworkspace.ws.list.nothingFound') : t('libreworkspace.ws.list.nothingThere')}

		</p>
	{/if}
{:else}
	<ul class="divide-border bg-card divide-y rounded-lg border">
		{#each visible as item (key(item))}
			<li class="flex items-center {dense ? 'gap-2 px-2 py-1.5' : 'gap-4 px-4 py-3'}">
				{@render row(item)}
			</li>
		{/each}
	</ul>
{/if}
