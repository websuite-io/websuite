/**
 * Rückgängig und Wiederholen des Blockeditors: ein Stapel aus Schnappschüssen des Dokuments.
 *
 * Tippen in demselben Block innerhalb von `MERGE_MS` ist ein Schritt (`key` = Kennung des Blocks), höchstens
 * `MAX_STEPS` Schritte. Zu jedem Schnappschuss gehört, wo der Cursor stand (`Caret`), damit Rückgängig
 * Inhalt **und** Cursor zurückbringt. Der Editor fängt ⌘Z/Strg+Z ab - es gibt nur diesen einen Verlauf.
 */

import type { BlockDoc } from './schema.ts';

export const MAX_STEPS = 100;
export const MERGE_MS = 1000;

export type Caret = { id: string; offset: number; draft?: string } | null;

type Step = { doc: BlockDoc; caret: Caret };

export class History {
  private past: Step[] = [];
  private future: Step[] = [];
  private lastKey: string | null = null;
  private lastAt = 0;

  /**
   * Den Stand **vor** einer Änderung merken. Mit `key` (Tippen in einem Block) wird eine Folge kurz
   * hintereinander zu einem Schritt; ohne `key` (Block einfügen, verschieben, löschen) ist jede Änderung einer.
   */
  record(doc: BlockDoc, caret: Caret, key: string | null = null, now = Date.now()): void {
    const merge = key !== null && key === this.lastKey && now - this.lastAt < MERGE_MS && this.past.length > 0;
    if (!merge) {
      this.past.push({ doc: structuredClone(doc), caret });
      if (this.past.length > MAX_STEPS) this.past.shift();
    }
    this.future = [];
    this.lastKey = key;
    this.lastAt = now;
  }

  get canUndo(): boolean {
    return this.past.length > 0;
  }

  get canRedo(): boolean {
    return this.future.length > 0;
  }

  /** Zurück zum vorigen Stand; `current` ist der jetzige (für Wiederholen). */
  undo(current: BlockDoc, caret: Caret): Step | null {
    const step = this.past.pop();
    if (!step) return null;
    this.future.push({ doc: structuredClone(current), caret });
    this.lastKey = null;
    return step;
  }

  redo(current: BlockDoc, caret: Caret): Step | null {
    const step = this.future.pop();
    if (!step) return null;
    this.past.push({ doc: structuredClone(current), caret });
    this.lastKey = null;
    return step;
  }
}
