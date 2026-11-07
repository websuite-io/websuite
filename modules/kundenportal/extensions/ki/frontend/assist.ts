import { safeHref } from '#core/design/safeHref.ts';
import { messageText, type KiMessage } from '#modules/ki/public/index.ts';

/**
 * Was der Chat im Portal ohne Svelte rechnet - geprüft in `assist.test.ts`.
 */

/** So viele der letzten Nachrichten gehen als Verlauf mit (der Server nimmt ohnehin nur so viele). */
export const HISTORY = 12;
const TITLE_LENGTH = 80;

/** Der Rumpf für `/api/portal/ki/ask`: der Verlauf als Rolle und Text - nichts liegt am Server. */
export function askBody(messages: Pick<KiMessage, 'role' | 'parts'>[]): { messages: { role: string; content: string }[] } {
  return {
    messages: messages
      .filter((m) => m.role === 'user' || m.role === 'assistant')
      .map((m) => ({ role: m.role, content: messageText(m) }))
      .filter((m) => m.content.trim())
      .slice(-HISTORY)
  };
}

/**
 * „Daraus ein Anliegen machen“: Betreff aus der ersten Frage, Beschreibung aus der letzten Frage
 * und der Antwort darauf - `null`, solange niemand gefragt hat.
 */
export function requestFromChat(
  messages: Pick<KiMessage, 'role' | 'parts'>[],
  labels: { question: string; answer: string }
): { title: string; description: string } | null {
  const asked = messages.filter((m) => m.role === 'user').map(messageText).filter((text) => text.trim());
  if (!asked.length) return null;
  const first = asked[0].replace(/\s+/g, ' ').trim();
  const title = first.length <= TITLE_LENGTH ? first : first.slice(0, TITLE_LENGTH - 1).trimEnd() + '…';
  const lastUser = messages.map((m, i) => ({ m, i })).filter(({ m }) => m.role === 'user').at(-1);
  const answer = lastUser
    ? messages
        .slice(lastUser.i + 1)
        .filter((m) => m.role === 'assistant')
        .map(messageText)
        .join('\n')
        .trim()
    : '';
  const question = asked.at(-1)?.trim() ?? '';
  const description = [`${labels.question}\n${question}`, answer ? `${labels.answer}\n${answer}` : ''].filter(Boolean).join('\n\n');
  return { title, description };
}

/**
 * Links in Antworten der KI im Portal: nur Adressen dieses Portals (`origin`), Mail und Telefon -
 * alles andere wird Text. Die Antwort ist fremder Text (Wissen, Anliegen): ein Link auf eine fremde
 * Seite im Namen des Unternehmens soll es nicht geben. Erst `safeHref` (`Markdown`), dann das.
 */
export function portalLink(href: string, origin: string = globalThis.location?.origin ?? ''): string | undefined {
  const safe = safeHref(href);
  if (!safe) return undefined;
  if (/^(mailto|tel):/i.test(safe)) return safe;
  if (!origin) return undefined;
  try {
    return new URL(safe, origin).origin === origin ? safe : undefined;
  } catch {
    return undefined;
  }
}
