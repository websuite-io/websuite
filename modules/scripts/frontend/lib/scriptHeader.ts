import { writable } from 'svelte/store';

/**
 * A nudge from the title in the layout to the editor below it.
 *
 * The script's title and description are drawn by the layout, once, at the
 * top - the edit page used to draw them a second time in a card of its own,
 * which is why the title appeared twice. Now there is one title, and clicking
 * it opens the fields for it in the page underneath.
 *
 * A counter rather than a flag: clicking the title again should reopen the
 * editor even if it was closed in between, and a boolean that is already
 * true says nothing.
 */
export const editHeaderRequests = writable(0);

export function requestHeaderEdit(): void {
  editHeaderRequests.update((count) => count + 1);
}
