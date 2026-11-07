import { safeHref } from '#core/design/safeHref.ts';

/**
 * Text einer Mail in Stücke: Text und Links. Ein Link ist nur, was `safeHref` als Web- oder
 * Mailadresse durchlässt - `javascript:` und Co. bleiben Text. Gerendert wird mit `{…}` und `<a>`,
 * nie als HTML.
 */
export type Piece = { text: string; href?: string };

const URL_PATTERN = /\b(?:https?:\/\/|mailto:)[^\s<>()"']+/gi;

export function pieces(text: string): Piece[] {
  const out: Piece[] = [];
  let last = 0;
  for (const match of text.matchAll(URL_PATTERN)) {
    const raw = match[0].replace(/[.,;:!?]+$/, '');
    const start = match.index ?? 0;
    if (start > last) out.push({ text: text.slice(last, start) });
    const href = safeHref(raw);
    out.push(href ? { text: raw, href } : { text: raw });
    last = start + raw.length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}

/** Zitierte Zeilen (`> …`) am Ende einer Antwort - zum Einklappen. */
export function splitQuote(text: string): { body: string; quote: string } {
  const lines = text.split('\n');
  let cut = lines.length;
  for (let i = lines.length - 1; i >= 0; i--) {
    const line = lines[i].trim();
    if (line.startsWith('>') || line === '') cut = i;
    else break;
  }
  // Die Zeile „Am … schrieb …:“ gehört zum Zitat.
  if (cut < lines.length && cut > 0 && /:\s*$/.test(lines[cut - 1]) && /(schrieb|wrote)/i.test(lines[cut - 1])) cut -= 1;
  const quote = lines.slice(cut).join('\n').trim();
  return quote.includes('>') ? { body: lines.slice(0, cut).join('\n').trimEnd(), quote } : { body: text, quote: '' };
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/**
 * Der Name des Absenders - einer, der wie eine Adresse aussieht (`chef@firma.de <x@fremd.example>`),
 * gilt nicht: die echte Adresse soll niemand übersehen.
 */
export function senderName(message: { from_name: string; from_addr: string }): string {
  const name = (message.from_name ?? '').trim();
  return name && !name.includes('@') ? name : '';
}

/** Absender für Listen: Name mit Adresse, ohne Namen nur die Adresse - die Adresse steht immer da. */
export function sender(message: { from_name: string; from_addr: string }): string {
  const name = senderName(message);
  return name ? `${name} <${message.from_addr}>` : message.from_addr;
}
