<script lang="ts">
	import { Toaster as Sonner, type ToasterProps as SonnerProps } from "svelte-sonner";
	import { theme } from "#core/design/theme.ts";
	import Loader2Icon from '@lucide/svelte/icons/loader-2';
	import CircleCheckIcon from '@lucide/svelte/icons/circle-check';
	import OctagonXIcon from '@lucide/svelte/icons/octagon-x';
	import InfoIcon from '@lucide/svelte/icons/info';
	import TriangleAlertIcon from '@lucide/svelte/icons/triangle-alert';

	let { ...restProps }: SonnerProps = $props();

	/*
	 * Die Helligkeit kommt aus `stores/theme`, nicht von `mode-watcher`.
	 *
	 * Der Generator liest sie dort. Jenes Paket führt aber seine eigene
	 * Helligkeit und schreibt sie nur, wenn man auch sein `<ModeWatcher />`
	 * rendert - sonst steht dort dauerhaft „hell", und im Dunkelmodus wäre der
	 * Toast der einzige weisse Fleck auf dem Schirm.
	 *
	 * Dieses Projekt hat seine Helligkeit schon, samt Inline-Skript in
	 * `app.html`, das sie vor dem ersten Zeichnen setzt. Zwei Quellen für
	 * dasselbe wäre eine zu viel - also liest der Toaster die vorhandene, und
	 * das Paket ist wieder aus `package.json` verschwunden.
	 *
	 * Eine Regel für alle Meldungen (Toasts, Verbindung, neue Fassung): sie stehen
	 * **untereinander** (`expand`), statt sich zu einem Stapel zu überdecken, und kommen
	 * und gehen mit der Bewegung von Sonner - neue unten, ältere rücken weich nach oben.
	 * Höchstens fünf auf einmal; was darüber hinaus kommt, wartet.
	 * Ohne Schliessen-Knopf: Meldungen gehen nach fünf Sekunden von selbst, wegwischen geht
	 * trotzdem.
	 *
	 * **Farbig je Art** (`richColors`): Fehler rot, Erfolg grün, Warnung gelb, Hinweis blau -
	 * Fläche, Rand und Schrift aus den Tokens der Hinweiskästen (`--toast-*` in `app.css`),
	 * also passend in Hell und Dunkel. Laden und Meldungen ohne Art bleiben neutral.
	 */
	const COLORS = ['success', 'info', 'warning', 'error']
		.map((kind) => `--${kind}-bg: var(--toast-${kind}-bg); --${kind}-border: var(--toast-${kind}-border); --${kind}-text: var(--toast-${kind}-text);`)
		.join(' ');

	/*
	 * Der Knopf in einer Meldung („Erneut versuchen“) in der Farbe ihrer Art, aber ruhig: leicht
	 * getönte Fläche, Rand und Schrift wie die Meldung, beim Überfahren etwas kräftiger. Mit `!`,
	 * weil die Regel von Sonner ohne Ebene steht und jede Utility sonst verlöre. Die Klassen stehen
	 * ausgeschrieben, damit Tailwind sie findet.
	 */
	const BUTTON = {
		error:
			'[&_[data-button]]:bg-destructive/15! [&_[data-button]]:text-destructive-subtle-foreground! [&_[data-button]]:ring-1! [&_[data-button]]:ring-destructive-border! [&_[data-button]:hover]:bg-destructive/25!',
		success:
			'[&_[data-button]]:bg-success/15! [&_[data-button]]:text-success-subtle-foreground! [&_[data-button]]:ring-1! [&_[data-button]]:ring-success-border! [&_[data-button]:hover]:bg-success/25!',
		warning:
			'[&_[data-button]]:bg-warning/20! [&_[data-button]]:text-warning-subtle-foreground! [&_[data-button]]:ring-1! [&_[data-button]]:ring-warning-border! [&_[data-button]:hover]:bg-warning/30!',
		info: '[&_[data-button]]:bg-info/15! [&_[data-button]]:text-info-subtle-foreground! [&_[data-button]]:ring-1! [&_[data-button]]:ring-info-border! [&_[data-button]:hover]:bg-info/25!'
	};
</script>

<Sonner
	theme={$theme}
	class="toaster group"
	expand
	visibleToasts={5}
	gap={8}
	duration={5000}
	richColors
	style="--normal-bg: var(--color-popover); --normal-text: var(--color-popover-foreground); --normal-border: var(--color-border); {COLORS}"
	toastOptions={{
		classes: {
			toast: "cn-toast",
			...BUTTON,
		},
	}}
	{...restProps}
>
	{#snippet loadingIcon()}
		<Loader2Icon class="size-4 animate-spin" />
	{/snippet}
	{#snippet successIcon()}
		<CircleCheckIcon class="size-4" />
	{/snippet}
	{#snippet errorIcon()}
		<OctagonXIcon class="size-4" />
	{/snippet}
	{#snippet infoIcon()}
		<InfoIcon class="size-4" />
	{/snippet}
	{#snippet warningIcon()}
		<TriangleAlertIcon class="size-4" />
	{/snippet}
</Sonner>
