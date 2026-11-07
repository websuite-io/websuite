<script lang="ts">
	import { t } from '#core/i18n/i18n.svelte.ts';
	import type { AppHealth } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { healthLook } from '#modules/libreworkspace/frontend/ws/appHealth.ts';
	import { Badge } from '#core/design/ui/badge/index.ts';

	interface Props {
		health: AppHealth | undefined;
	}

	let { health }: Props = $props();

	const look = $derived(health ? healthLook(health.health) : null);
	const title = $derived(
		health?.detail.map((part) => `${part.name}: ${part.status || part.state}`).join('\n') ?? ''
	);
</script>

{#if health && look && health.health !== 'unknown'}
	<Badge variant="outline" {title} class="gap-1.5">
		<span class="size-2 rounded-full {look.dot}" aria-hidden="true"></span>
		{t(look.label)}

	</Badge>
{/if}
