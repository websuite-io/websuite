/**
 * Kein Server-Rendern.
 *
 * Die Begründung steht in `vite.config.ts` (am Plugin `sveltekit()`). Hier steht nur das Nötige, damit
 * SvelteKit es weiss - und es gilt für den ganzen Baum, weil diese Datei das
 * Wurzel-Layout begleitet.
 *
 * `prerender` bleibt aus: alles hinter dieser Zeile setzt eine Anmeldung
 * voraus, es gibt also keine Seite, deren Inhalt zur Bauzeit feststünde.
 */
export const ssr = false;
export const prerender = false;
