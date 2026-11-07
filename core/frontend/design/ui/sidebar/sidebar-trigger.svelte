<script lang="ts">
	import PanelLeftIcon from '@lucide/svelte/icons/panel-left';
	import { t } from '#core/i18n/i18n.svelte.ts';
	import { Button } from "#core/design/ui/button/index.ts";
	import { cn } from "#core/design/utils.ts";
	import { useSidebar } from "./context.svelte.js";
	import type { ComponentProps } from "svelte";

	let {
		ref = $bindable(null),
		class: className,
		onclick,
		...restProps
	}: ComponentProps<typeof Button> & {
		onclick?: (e: MouseEvent) => void;
	} = $props();

	const sidebar = useSidebar();
</script>

<Button
	bind:ref
	data-sidebar="trigger"
	data-slot="sidebar-trigger"
	variant="ghost"
	size="icon-sm"
	class={cn(className)}
	type="button"
	onclick={(e) => {
		onclick?.(e);
		sidebar.toggle();
	}}
	{...restProps}
>
	<PanelLeftIcon class="cn-rtl-flip" />
	<span class="sr-only">{t('ui.sidebar.toggle')}</span>
</Button>
