<script lang="ts">
	import { t } from '#core/i18n/i18n.svelte.ts';
	import { deleteCard, updateCardWithIcon, type Card } from '#modules/libreworkspace/frontend/ws/api/client.ts';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import {
		Dialog,
		DialogContent,
		DialogDescription,
		DialogFooter,
		DialogHeader,
		DialogTitle
	} from '#core/design/ui/dialog/index.ts';

	interface Props {
		card: Card;
		onClose: () => void;
		onDone: () => void;
	}

	let { card, onClose, onDone }: Props = $props();

	let busy = $state(false);
	let error = $state<string | null>(null);

	async function confirm() {
		busy = true;
		error = null;
		try {
			if (card.is_system) {
				// A DELETE would be undone by the Caddyfile sweep, which recreates
				// system tiles, so they are hidden instead.
				const form = new FormData();
				form.set('is_active', 'false');
				await updateCardWithIcon(card.id, form);
			} else {
				await deleteCard(card.id);
			}
			onDone();
		} catch (e) {
			error = e instanceof Error ? t(e.message) : String(e);
		} finally {
			busy = false;
		}
	}
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent class="sm:max-w-sm">
		<DialogHeader>
			<DialogTitle>
				{card.is_system ? t('libreworkspace.ws.tile.hideTitle') : t('libreworkspace.ws.tile.deleteTitle')}
			</DialogTitle>
			<DialogDescription>
				{#if card.is_system}
					{t('libreworkspace.ws.tile.hideText', { title: card.title })}
				{:else}
					{t('libreworkspace.ws.tile.deleteText', { title: card.title })}
				{/if}
			</DialogDescription>
		</DialogHeader>

		{#if error}
			<Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>
		{/if}

		<DialogFooter>
			<Button variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
			<Button variant="destructive" disabled={busy} onclick={confirm}>
				{card.is_system ? t('libreworkspace.ws.tile.hide') : t('common.delete')}

			</Button>
		</DialogFooter>
	</DialogContent>
</Dialog>
