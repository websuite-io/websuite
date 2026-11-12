/**
 * Welche Blöcke es gibt - die des Core und die, die Module anmelden (`ModuleEntry.blocks`, wie Widgets).
 *
 * Ein Block eines Moduls heißt `<modul>.<name>` (`learn.quiz`); was in seinen `attrs` stehen darf, prüft das
 * Modul am Server (`register_block`). Ist das Modul aus, fehlt der Block hier (`modules.blocks` nimmt nur
 * eingeschaltete) - das Dokument behält ihn, der Editor zeigt einen Platzhalter.
 */

import type { Component } from 'svelte';
import type { IconName } from '#core/shell/registry.ts';
import { newBlock, type Block, type Span } from './schema.ts';

export type BlockCategory = 'text' | 'media' | 'other';

/** Was die Komponente eines Modulblocks bekommt. */
export interface BlockProps {
  block: Block;
  readonly: boolean;
  /** Nur im Editor: den Block ändern (neue `attrs`, neuer Text). */
  onchange?: (patch: { attrs?: Record<string, unknown>; text?: Span[] }) => void;
}

export interface BlockDefinition {
  /** Bei Modulen `<modul>.<name>`; so steht er in jedem gespeicherten Dokument. */
  type: string;
  /** Ein Schlüssel für `t()`. */
  title: string;
  /** Weitere Suchwörter für das `/`-Menü, als Schlüssel für `t()`. */
  keywords?: string[];
  icon: IconName;
  category: BlockCategory;
  /** Hat der Block Text (Abschnitte)? */
  text?: boolean;
  /** Bei Medienblöcken: welche Dateien passen (wie `accept` am `<input type="file">`, leer = alle). */
  accept?: string;
  /** Die `attrs` eines neuen Blocks. */
  create?: () => Record<string, unknown> | undefined;
  /** Die Komponenten - erst geladen, wenn der Block gezeigt wird. Ohne `view` zeigt die Ansicht nur den Text. */
  edit?: () => Promise<{ default: Component<BlockProps> }>;
  view?: () => Promise<{ default: Component<BlockProps> }>;
}

export interface RegisteredBlock extends BlockDefinition {
  /** `core` oder das Modul, das ihn angemeldet hat. */
  module: string;
}

export class BlockRegistryError extends Error {}

/** Die Blöcke des Core - ohne Präfix. Gezeichnet werden sie von `BlockEditor`/`BlockView` selbst. */
export const CORE_BLOCKS: BlockDefinition[] = [
  { type: 'paragraph', title: 'editor.block.paragraph', icon: 'Type', category: 'text', text: true, keywords: ['editor.kw.text'] },
  { type: 'heading', title: 'editor.block.heading1', icon: 'Heading1', category: 'text', text: true, create: () => ({ level: 1 }), keywords: ['editor.kw.heading'] },
  { type: 'heading', title: 'editor.block.heading2', icon: 'Heading2', category: 'text', text: true, create: () => ({ level: 2 }), keywords: ['editor.kw.heading'] },
  { type: 'heading', title: 'editor.block.heading3', icon: 'Heading3', category: 'text', text: true, create: () => ({ level: 3 }), keywords: ['editor.kw.heading'] },
  { type: 'bullet', title: 'editor.block.bullet', icon: 'List', category: 'text', text: true, keywords: ['editor.kw.list'] },
  { type: 'numbered', title: 'editor.block.numbered', icon: 'ListOrdered', category: 'text', text: true, keywords: ['editor.kw.list'] },
  { type: 'todo', title: 'editor.block.todo', icon: 'ListChecks', category: 'text', text: true, create: () => ({ checked: false }), keywords: ['editor.kw.todo'] },
  { type: 'quote', title: 'editor.block.quote', icon: 'Quote', category: 'text', text: true, create: () => ({ variant: 'quote' }) },
  { type: 'quote', title: 'editor.block.info', icon: 'Info', category: 'text', text: true, create: () => ({ variant: 'info' }), keywords: ['editor.kw.callout'] },
  { type: 'divider', title: 'editor.block.divider', icon: 'Minus', category: 'other' },
  { type: 'button', title: 'editor.block.button', icon: 'MousePointerClick', category: 'other', text: true, create: () => ({ href: null }), keywords: ['editor.kw.link'] },
  { type: 'image', title: 'editor.block.image', icon: 'Image', category: 'media', accept: 'image/*', create: () => ({ media: null, alt: '' }), keywords: ['editor.kw.image'] },
  { type: 'video', title: 'editor.block.video', icon: 'Video', category: 'media', accept: 'video/*', create: () => ({ media: null, poster: null, captions: null }) },
  { type: 'audio', title: 'editor.block.audio', icon: 'Volume2', category: 'media', accept: 'audio/*', create: () => ({ media: null, name: '' }), keywords: ['editor.kw.audio'] },
  { type: 'file', title: 'editor.block.file', icon: 'File', category: 'media', accept: '', create: () => ({ media: null, name: '' }), keywords: ['editor.kw.file'] }
];

/** Die Medienblöcke des Core - nur angeboten, wenn das einbindende Modul eine Ablage (`media`) gibt. */
export const MEDIA_TYPES = ['image', 'video', 'audio', 'file'];

/** Was ein Editor anbietet: erlaubte Arten, Medien nur mit Ablage. Gleich für `/`-Menü und Palette. */
export function offeredBlocks(blocks: RegisteredBlock[], allowed: string[] | undefined, withMedia: boolean): RegisteredBlock[] {
  return blocks.filter((block) => (allowed ? allowed.includes(block.type) : true) && (withMedia || !MEDIA_TYPES.includes(block.type)));
}

/** Eine eindeutige Kennung je Eintrag (Überschrift 1–3 haben dieselbe Art) - fürs Ziehen aus der Palette. */
export function blockKey(block: BlockDefinition): string {
  return `${block.type}#${block.title}`;
}

/** Datentyp beim Ziehen eines Blocks aus der Palette. */
export const DRAG_TYPE = 'application/x-websuite-block';

/** Welcher Medienblock zu einer hineingezogenen Datei passt - sonst `file`. */
export function blockForFile(blocks: RegisteredBlock[], mime: string): RegisteredBlock | undefined {
  const media = blocks.filter((block) => MEDIA_TYPES.includes(block.type));
  const fits = (accept: string | undefined) => Boolean(accept) && accept!.split(',').some((pattern) => {
    const p = pattern.trim();
    return p.endsWith('/*') ? mime.startsWith(p.slice(0, -1)) : p === mime;
  });
  return media.find((block) => fits(block.accept)) ?? media.find((block) => block.type === 'file');
}

/** Die Blöcke des Core und aller Module zu einer Liste - laut scheitern bei doppelter Art oder fehlendem Präfix. */
export function collectBlocks(entries: { id: string; blocks?: BlockDefinition[] }[]): RegisteredBlock[] {
  const out: RegisteredBlock[] = CORE_BLOCKS.map((block) => ({ ...block, module: 'core' }));
  const seen = new Map<string, string>(CORE_BLOCKS.map((block) => [block.type, 'core']));
  for (const entry of entries) {
    for (const block of entry.blocks ?? []) {
      const other = seen.get(block.type);
      if (other) throw new BlockRegistryError(`Der Block "${block.type}" ist schon von "${other}" angemeldet.`);
      if (!block.type.startsWith(`${entry.id}.`)) {
        throw new BlockRegistryError(`Der Block "${block.type}" muss mit dem Modulnamen beginnen: "${entry.id}.…".`);
      }
      seen.set(block.type, entry.id);
      out.push({ ...block, module: entry.id });
    }
  }
  return out;
}

/** Die Einträge des `/`-Menüs, die zur Eingabe passen - Titel, Suchwörter und Art, in der Sprache der Oberfläche. */
export function matchBlocks(
  blocks: RegisteredBlock[],
  query: string,
  t: (key: string) => string,
  allowed?: string[]
): RegisteredBlock[] {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return blocks.filter((block) => {
    if (allowed && !allowed.includes(block.type)) return false;
    const hay = [t(block.title), block.type, ...(block.keywords ?? []).map(t)].join(' ').toLowerCase();
    return words.every((word) => hay.includes(word));
  });
}

/** Hat diese Art Text? Unbekannte Arten nicht (ihr Platzhalter ist nicht bearbeitbar). */
export function hasText(blocks: RegisteredBlock[], type: string): boolean {
  return blocks.some((block) => block.type === type && block.text);
}

/** Ein neuer Block nach seiner Definition - Blöcke ohne Text bekommen keine Abschnitte. */
export function createBlock(def: BlockDefinition): Block {
  const block = newBlock(def.type, def.create?.());
  if (!def.text) delete block.text;
  return block;
}
