<script lang="ts">
	import { Slider as SliderPrimitive } from "bits-ui";
	import { cn, type WithoutChildrenOrChild } from "#core/design/utils.ts";
	/*
	 * Abweichung von der Registry: `data-[orientation=…]` statt `data-horizontal`.
	 *
	 * Der Generator schreibt `data-horizontal:`/`data-vertical:`, bits-ui 2.19
	 * setzt aber `data-orientation="…"`. Die Varianten trafen damit auf nichts.
	 * Hier war das sichtbar: die Schiene bekam kein `h-1` und war damit null
	 * Pixel hoch - die Regler im Design-Editor hatten keine sichtbare Bahn.
	 *
	 * Dieselbe Umstellung steht in `tabs/`, `separator/`, `slider/` und
	 * `core/frontend/design/ui/field/field-description.svelte` - die ausfuehrliche Begruendung in
	 * `core/frontend/design/ui/tabs/tabs.svelte`.
	 */

	let {
		ref = $bindable(null),
		value = $bindable(),
		orientation = "horizontal",
		class: className,
		label = undefined,
		...restProps
	}: WithoutChildrenOrChild<SliderPrimitive.RootProps> & {
		/** Name des Griffs für Bildschirmleser - der Griff ist das Bedienelement, nicht die Schiene (axe, Core 1.3.8). */
		label?: string;
	} = $props();
</script>

<!--
Discriminated Unions + Destructing (required for bindable) do not
get along, so we shut typescript up by casting `value` to `never`.
-->
<SliderPrimitive.Root
	bind:ref
	bind:value={value as never}
	data-slot="slider"
	{orientation}
	class={cn(
		"data-[orientation=vertical]:min-h-40 relative flex w-full touch-none items-center select-none data-disabled:opacity-50 data-[orientation=vertical]:h-full data-[orientation=vertical]:w-auto data-[orientation=vertical]:flex-col",
		className
	)}
	{...restProps}
>
	{#snippet children({ thumbItems })}
		<span
			data-slot="slider-track"
			data-orientation={orientation}
			class={cn(
				"bg-muted rounded-full data-[orientation=horizontal]:h-1 data-[orientation=horizontal]:w-full data-[orientation=vertical]:h-full data-[orientation=vertical]:w-1 relative grow overflow-hidden data-[orientation=horizontal]:w-full data-[orientation=vertical]:h-full"
			)}
		>
			<SliderPrimitive.Range
				data-slot="slider-range"
				class={cn(
					"bg-primary absolute select-none data-[orientation=horizontal]:h-full data-[orientation=vertical]:w-full"
				)}
			/>
		</span>
		{#each thumbItems as thumb (thumb.index)}
			<SliderPrimitive.Thumb
				data-slot="slider-thumb"
				index={thumb.index}
				aria-label={label}
				class="border-ring ring-ring/50 relative size-3 rounded-full border bg-white transition-[color,box-shadow] after:absolute after:-inset-2 hover:ring-3 focus-visible:ring-3 focus-visible:outline-hidden active:ring-3 block shrink-0 select-none disabled:pointer-events-none disabled:opacity-50"
			/>
		{/each}
	{/snippet}
</SliderPrimitive.Root>
