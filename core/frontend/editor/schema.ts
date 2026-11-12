/**
 * Das Format des Blockeditors - dasselbe wie am Server (`core/backend/platform/blockdoc.py`).
 *
 * Ein Dokument ist `{ schemaVersion, content: Block[] }`, ein Block `{ id, type, attrs?, text? }`, sein Text
 * eine Liste von Abschnitten mit Marken. Der Server prüft jedes Dokument beim Speichern (`validate`); hier
 * steht, was der Browser zum Bearbeiten braucht: Typen, Grenzen (`LIMITS`, gleich wie am Server - ein Test
 * vergleicht beide), neue Blöcke, `upgrade` beim Laden und Text ohne Auszeichnung.
 *
 * Eine **neuere** Fassung, als dieser Browser kennt, öffnet nur zum Lesen (`readonlyVersion`).
 */

export const SCHEMA_VERSION = 1;

export const LIMITS = {
  bytes: 512 * 1024,
  blocks: 2000,
  chars: 20_000,
  spans: 500,
  key: 64,
  href: 2000,
  alt: 500
} as const;

export const MARKS = ['bold', 'italic', 'code', 'link'] as const;
export type Mark = (typeof MARKS)[number];

export type Span = { text: string; marks?: Mark[]; href?: string };

export type Block = {
  id: string;
  type: string;
  attrs?: Record<string, unknown>;
  text?: Span[];
};

export type BlockDoc = { schemaVersion: number; content: Block[] };

export function newId(): string {
  return crypto.randomUUID();
}

export function emptyDoc(): BlockDoc {
  return { schemaVersion: SCHEMA_VERSION, content: [] };
}

/** Ein neuer Block mit frischer Kennung. */
export function newBlock(type: string, attrs?: Record<string, unknown>, text: Span[] = []): Block {
  return { id: newId(), type, ...(attrs ? { attrs } : {}), text };
}

/** Eine Kopie mit neuen Kennungen - beim Duplizieren und Einfügen. */
export function withNewIds(blocks: Block[]): Block[] {
  return blocks.map((block) => ({ ...structuredClone(block), id: newId() }));
}

/** Kennt dieser Browser die Fassung nicht (neuer)? Dann nur lesen. */
export function readonlyVersion(doc: { schemaVersion?: unknown }): boolean {
  return typeof doc.schemaVersion === 'number' && doc.schemaVersion > SCHEMA_VERSION;
}

/**
 * Ein geladenes Dokument zum Bearbeiten: alte Fassungen angehoben, Text als Zeichenkette wird ein
 * Abschnitt, fehlende und doppelte Kennungen neu. Etwas, das kein Dokument ist, wird ein leeres.
 */
export function upgrade(value: unknown): BlockDoc {
  if (!value || typeof value !== 'object' || !Array.isArray((value as BlockDoc).content)) return emptyDoc();
  const source = value as BlockDoc;
  const seen = new Set<string>();
  const content: Block[] = [];
  for (const raw of source.content) {
    if (!raw || typeof raw !== 'object' || typeof raw.type !== 'string') continue;
    const block: Block = { ...raw };
    if (typeof block.id !== 'string' || !block.id || seen.has(block.id)) block.id = newId();
    seen.add(block.id);
    const text = (raw as { text?: unknown }).text;
    if (typeof text === 'string') block.text = text ? [{ text }] : [];
    content.push(block);
  }
  return { schemaVersion: readonlyVersion(source) ? source.schemaVersion : SCHEMA_VERSION, content };
}

export function spansText(spans: Span[] | undefined): string {
  return (spans ?? []).map((span) => span.text).join('');
}

/** Der Text ohne Auszeichnung, ein Block je Zeile - wie `plain_text` am Server. */
export function plainText(doc: BlockDoc): string {
  const lines: string[] = [];
  for (const block of doc.content) {
    lines.push(spansText(block.text));
    if (block.type === 'image' && typeof block.attrs?.alt === 'string') lines.push(block.attrs.alt);
  }
  return lines.filter(Boolean).join('\n');
}
