import type { WidgetOption } from '#core/shell/widgets.ts';
import { loadKinds, type Kind } from './zahlen';

/**
 * Was sich zählen lässt, für die Auswahl in Kennzahl und Verlauf und für den Titel eines Exemplars -
 * beim ersten Bedarf geholt, dann gemerkt (wie die Kalender in `dashboard.calendar`).
 */
let kinds = $state<Kind[]>([]);
let started = false;

function ensure(): void {
  if (started) return;
  started = true;
  loadKinds()
    .then((found) => (kinds = found))
    .catch(() => (started = false));
}

/** Die Auswahl - `label` ist der Schlüssel des Moduls, der Dialog übersetzt ihn. */
export function kindOptions(): WidgetOption[] {
  ensure();
  return kinds.map((k) => ({ value: k.name, label: k.label }));
}

/** Der Schlüssel des Namens einer Art - oder `undefined`, solange sie (noch) nicht bekannt ist. */
export function kindLabel(name: unknown): string | undefined {
  ensure();
  return kinds.find((k) => k.name === name)?.label;
}
