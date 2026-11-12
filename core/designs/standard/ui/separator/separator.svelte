<script lang="ts">
	import { Separator as SeparatorPrimitive } from "bits-ui";
	import { cn } from "#core/design/utils.ts";
	/*
	 * Abweichung von der Registry: `data-[orientation=…]` statt `data-horizontal`.
	 *
	 * Der Generator schreibt `data-horizontal:`/`data-vertical:`, bits-ui 2.19
	 * setzt aber `data-orientation="…"`. Die Varianten trafen damit auf nichts.
	 * Hier war das sichtbar: ein waagerechter Trenner bekam weder `h-px` noch
	 * `w-full` und war damit unsichtbar.
	 *
	 * Dieselbe Umstellung steht in `tabs/`, `separator/`, `slider/` und
	 * `core/frontend/design/ui/field/field-description.svelte` - siehe die ausfuehrliche Begruendung in
	 * `core/frontend/design/ui/tabs/tabs.svelte`.
	 */

	let {
		ref = $bindable(null),
		class: className,
		"data-slot": dataSlot = "separator",
		...restProps
	}: SeparatorPrimitive.RootProps = $props();
</script>

<SeparatorPrimitive.Root
	bind:ref
	data-slot={dataSlot}
	class={cn(
		"shrink-0 bg-border data-[orientation=horizontal]:h-px data-[orientation=horizontal]:w-full data-[orientation=vertical]:w-px data-[orientation=vertical]:self-stretch",
		className
	)}
	{...restProps}
/>
