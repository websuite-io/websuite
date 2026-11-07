<script lang="ts">
	import { Button, type ButtonProps } from "#core/design/ui/button/index.ts";
	import { cn } from "#core/design/utils.ts";

	let {
		ref = $bindable(null),
		class: className,
		variant = "ghost",
		size = "icon-xs",
		...restProps
	}: ButtonProps = $props();
</script>

<Button
	bind:ref
	data-slot="attachment-action"
	{variant}
	{size}
	class={cn(className)}
	{...restProps}
/>
