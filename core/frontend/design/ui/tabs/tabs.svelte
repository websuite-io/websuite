<script lang="ts">
	import { Tabs as TabsPrimitive } from "bits-ui";
	import { cn } from "#core/design/utils.ts";

	/*
	 * Abweichung von der Registry: `data-[orientation=…]` statt `data-horizontal`.
	 *
	 * Der Generator schreibt `data-horizontal:` und `data-vertical:` - bits-ui
	 * 2.19 setzt aber `data-orientation="horizontal"`. Die Varianten trafen damit
	 * auf nichts, und weil der Wurzelknoten `flex` ist und sein `flex-col` nie
	 * bekam, standen Kopfbereich und Reiterinhalt **nebeneinander** statt
	 * untereinander. Tailwind erzeugte brav `[data-horizontal]`-Regeln, die auf
	 * kein Element im Dokument passten - ein Fehler, den keine Prüfung meldet,
	 * weil formal alles stimmt.
	 *
	 * Dieselbe Umstellung steht in `tabs-list.svelte` und `tabs-trigger.svelte`.
	 *
	 * Verwandt, gleiche Ursache: `data-open:`/`data-closed:` trafen auf bits-uis
	 * `data-state="open"` und blieben wirkungslos - in `tooltip/`,
	 * `dropdown-menu/`, `select/`, `sheet/` und `sidebar/` zusammen 45 Mal,
	 * also stumme Ein- und Ausblendungen quer durch die Oberflaeche. Dort heisst
	 * es jetzt `data-[state=open]:`.
	 *
	 * Und `sidebar-menu-button` rendert sein `data-active` nur noch, wenn es wahr
	 * ist: ein `data-active="false"` haette `[data-active]` getroffen und jeden
	 * Eintrag dauerhaft aktiv aussehen lassen.
	 * Wer die Komponenten neu zieht (`shadcn-svelte add -o tabs`), holt den
	 * Fehler zurück, solange die Registry und bits-ui sich hier uneinig sind.
	 */

	let {
		ref = $bindable(null),
		value = $bindable(""),
		class: className,
		...restProps
	}: TabsPrimitive.RootProps = $props();
</script>

<TabsPrimitive.Root
	bind:ref
	bind:value
	data-slot="tabs"
	class={cn("gap-2 group/tabs flex data-[orientation=horizontal]:flex-col", className)}
	{...restProps}
/>
