<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
	import { toast } from 'svelte-sonner';
	import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
	import { Button } from '#core/design/ui/button/index.ts';
	import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
	import { Input } from '#core/design/ui/input/index.ts';
	import { Label } from '#core/design/ui/label/index.ts';
	import { ApiError, setUserPassword, type DirectoryUser } from '#modules/libreworkspace/frontend/ws/api/client.ts';

	/** Ein neues Passwort für einen Benutzer setzen. */
	let { user, onClose }: { user: DirectoryUser; onClose: () => void } = $props();

	let password = $state('');
	let repeat = $state('');
	let busy = $state(false);
	let error = $state<string | null>(null);
	const mismatch = $derived(repeat.length > 0 && password !== repeat);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		if (mismatch) return;
		busy = true;
		error = null;
		try {
			await setUserPassword(user.cn, password);
			toast.success(t('libreworkspace.ws.users.passwordSet'), { description: user.username });
			onClose();
		} catch (e) {
			error = e instanceof ApiError ? (e.fields?.password?.join(' ') ?? t(e.detail ?? e.code)) : String(e);
		} finally {
			busy = false;
		}
	}
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
	<DialogContent class="sm:max-w-sm">
		<DialogHeader>
			<DialogTitle>{t('libreworkspace.ws.users.passwordTitle', { name: user.display_name || user.username })}</DialogTitle>

		</DialogHeader>
		<form onsubmit={submit} class="space-y-4">
			<div class="space-y-1.5">
				<Label for="p-new">{t('libreworkspace.ui.neuesPasswort')}</Label>
				<Input id="p-new" type="password" bind:value={password} required autocomplete="new-password" />
			</div>
			<div class="space-y-1.5">
				<Label for="p-repeat">{t('libreworkspace.ws.users.repeat')}</Label>
				<Input id="p-repeat" type="password" bind:value={repeat} required autocomplete="new-password" />
				{#if mismatch}<p class="text-destructive text-sm">{t('libreworkspace.ui.dieBeidenEingabenSindNicht')}</p>{/if}
			</div>
			{#if error}<Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>{/if}
			<DialogFooter>
				<Button type="button" variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
				<Button type="submit" disabled={busy || mismatch || !password}>{busy ? t('libreworkspace.ws.users.setting') : t('libreworkspace.ws.users.set')}
</Button>
			</DialogFooter>
		</form>
	</DialogContent>
</Dialog>
