import { redirect } from '@sveltejs/kit';

/**
 * The read-along mode and the audio practice page were merged into one; this
 * keeps existing links and bookmarks working.
 */
export function load({ params }) {
  redirect(308, `/scripts/${params.id}/audio-practice`);
}
