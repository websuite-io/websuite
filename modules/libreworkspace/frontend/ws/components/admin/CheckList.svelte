<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { Checkbox } from '#core/design/ui/checkbox/index.ts';
	import { Input } from '#core/design/ui/input/index.ts';

	/**
	 * Eine Auswahl aus einer Liste - Gruppen eines Benutzers, Mitglieder einer
	 * Gruppe. Mit Suche, sobald es mehr als acht Einträge sind.
	 */
	interface Option {
		value: string;
		label: string;
		hint?: string;
		disabled?: boolean;
	}
	interface Props {
		options: Option[];
		selected: string[];
		label: string;
		empty?: string;
	}

	let { options, selected = $bindable(), label, empty = t('libreworkspace.ws.check.empty') }: Props = $props();
	let query = $state('');

	const visible = $derived(
		query.trim()
			? options.filter((o) => `${o.label} ${o.hint ?? ''}`.toLowerCase().includes(query.trim().toLowerCase()))
			: options
	);

	function toggle(value: string, on: boolean) {
		selected = on ? [...new Set([...selected, value])] : selected.filter((v) => v !== value);
	}
</script>

<div class="space-y-1.5">
	{#if options.length > 8}
		<Input bind:value={query} placeholder={t('libreworkspace.ui.suchen')} aria-label={t('libreworkspace.ws.check.search', { label })}
 class="h-8" />
	{/if}
	{#if options.length === 0}
		<p class="text-muted-foreground text-sm">{empty}</p>
	{:else}
		<ul class="bg-muted/40 max-h-56 space-y-0.5 overflow-y-auto rounded-md border p-1.5" aria-label={label}>
			{#each visible as option (option.value)}
				<li>
					<label
						class="hover:bg-accent flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm {option.disabled
							? 'cursor-not-allowed opacity-50'
							: ''}"
					>
						<Checkbox
							checked={selected.includes(option.value)}
							disabled={option.disabled}
							onCheckedChange={(v) => toggle(option.value, v === true)}
						/>
						<span class="min-w-0 flex-1 truncate">{option.label}</span>
						{#if option.hint}<span class="text-muted-foreground truncate text-xs">{option.hint}</span>{/if}
					</label>
				</li>
			{/each}
		</ul>
	{/if}
</div>
