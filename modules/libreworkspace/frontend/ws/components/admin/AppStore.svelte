<script lang="ts">
	import AppList from '#modules/libreworkspace/frontend/ws/components/admin/AppList.svelte';
	import CustomAppDialog from '#modules/libreworkspace/frontend/ws/components/app/CustomAppDialog.svelte';
	import { openApp } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

	let creating = $state(false);
</script>

<AppList mode="store" onCreateCustom={() => (creating = true)} />

{#if creating}
	<CustomAppDialog
		onClose={() => (creating = false)}
		onCreated={(appId) => {
			creating = false;
			// Straight into its window: the generated scripts can still be
			// adjusted there before anything is installed.
			openApp({ id: appId, installed: false });
		}}
	/>
{/if}
