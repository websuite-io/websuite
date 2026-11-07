<script lang="ts">
	import { cn, type WithElementRef } from "#core/design/utils.ts";
	import type { HTMLAttributes } from "svelte/elements";
	/*
	 * Abweichung von der Registry: `data-[orientation=…]` statt `data-horizontal`.
	 *
	 * Der Generator schreibt `data-horizontal:`/`data-vertical:`, bits-ui 2.19
	 * setzt aber `data-orientation="…"`. Die Varianten trafen damit auf nichts.
	 * Hier war das sichtbar: nur `text-balance` an der Erklaerung eines
	 * waagerechten Feldes - kosmetisch, aber derselbe Fehler.
	 *
	 * Dieselbe Umstellung steht in `tabs/`, `separator/`, `slider/` und
	 * `core/frontend/design/ui/field/field-description.svelte` - die ausfuehrliche Begruendung in
	 * `core/frontend/design/ui/tabs/tabs.svelte`.
	 */

	let {
		ref = $bindable(null),
		class: className,
		children,
		...restProps
	}: WithElementRef<HTMLAttributes<HTMLParagraphElement>> = $props();
</script>

<p
	bind:this={ref}
	data-slot="field-description"
	class={cn(
		"text-muted-foreground text-left text-sm [[data-variant=legend]+&]:-mt-1.5 leading-normal font-normal group-has-data-[orientation=horizontal]/field:text-balance",
		"last:mt-0 nth-last-2:-mt-1",
		"[&>a]:underline [&>a]:underline-offset-4 [&>a:hover]:text-primary",
		className
	)}
	{...restProps}
>
	{@render children?.()}
</p>
