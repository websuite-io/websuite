import type { Rect } from '#core/shell/windows.ts';
import type { BarGeometry, SnapTarget, SnapZone } from './snap';

/**
 * Der Zustand des Andockens - neben dem Zustand der Fenster, den der Core hält
 * (`windowManager`). Der Core kennt nur „normal", „minimiert" und „maximiert";
 * ob ein Fenster an einem Bereich angedockt ist und welche Lage es vorher
 * hatte, gehört dem Desktop, der es zeichnet.
 *
 * Wie die Fenster selbst überlebt das kein Neuladen: der Core speichert die
 * Fenster nicht (`windowManager.svelte.ts`).
 */

/** Ein Fenster wird gerade gezogen - für die Vorschau und die Leiste in `WindowLayer.svelte`. */
export interface SnapDrag {
  id: string;
  /** Das Ziel unter dem Zeiger, oder keins. */
  target: SnapTarget | null;
  /** Die Leiste mit den Layouts, oder keine, wenn auf der Fläche keines passt. */
  bar: BarGeometry | null;
}

export interface Snapped {
  zone: SnapZone;
  /** Die Lage vor dem Andocken - Wegziehen bringt ihre Grösse zurück. */
  restore: Rect;
}

class SnapState {
  drag = $state<SnapDrag | null>(null);
  snapped = $state<Record<string, Snapped>>({});
}

export const snapState = new SnapState();
