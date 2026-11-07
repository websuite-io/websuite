import { ChatSession } from '#modules/ki/public/index.ts';
import { askBody } from './assist';

/**
 * Die eine Unterhaltung des Portals - im Speicher der Seite, nicht am Server: zu und wieder auf,
 * und sie ist noch da; neu geladen, und sie ist weg (Datenschutz, entschieden am 26.10.2026).
 * Der Server bekommt mit jeder Frage den Verlauf (`askBody`).
 */
export const session = new ChatSession(null, { api: '/api/portal/ki/ask', body: (messages) => askBody(messages) });
