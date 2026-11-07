<script lang="ts">
	import { t } from '#core/i18n/i18n.svelte.ts';
	import { Dialog as DialogPrimitive } from "bits-ui";
	import { Button } from "#core/design/ui/button/index.ts";
	import { cn, type WithElementRef } from "#core/design/utils.ts";
	import type { HTMLAttributes } from "svelte/elements";

	let {
		ref = $bindable(null),
		class: className,
		children,
		showCloseButton = false,
		...restProps
	}: WithElementRef<HTMLAttributes<HTMLDivElement>> & {
		showCloseButton?: boolean;
	} = $props();
</script>

<div
	bind:this={ref}
	data-slot="dialog-footer"
	class={cn("bg-muted/50 -mx-4 -mb-4 rounded-b-xl border-t p-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end", className)}
	{...restProps}
>
	{@render children?.()}
	{#if showCloseButton}
		<DialogPrimitive.Close>
			{#snippet child({ props })}
				<Button variant="outline" {...props}>{t('common.close')}</Button>
			{/snippet}
		</DialogPrimitive.Close>
	{/if}
</div>
