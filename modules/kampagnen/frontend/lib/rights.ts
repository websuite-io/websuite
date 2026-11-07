import { derived } from 'svelte/store';
import { currentUser } from '#core/auth/auth.ts';

/**
 * Darf dieses Konto auswerten - Übersicht und Herkunft je Lead? Administratoren immer, sonst mit dem
 * Recht `kampagnen.analytics` (Benutzer und Gruppen). Der Server prüft dasselbe; hier nur, damit die
 * Seite nicht erst lädt und dann scheitert.
 */
export const canAnalyze = derived(currentUser, (user) => !!user?.rights?.includes('kampagnen.analytics'));
