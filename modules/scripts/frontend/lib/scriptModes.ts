import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { BookOpen, Keyboard, MessagesSquare, Mic, Pencil, Trophy } from '@lucide/svelte';
import type { SideItem } from '#core/shell/sideList.ts';

type Icon = SideItem['icon'];

/**
 * Ein weiterer Modus eines Skripts - ein Platz für Erweiterungen (1.0, `scripts.video`: Teleprompter
 * und Aufnahme unter `/scripts/<id>/<path>`). Das Modul zeigt ihn nur, solange die Erweiterung an ist.
 */
export interface ScriptMode {
  /** Kennung der Erweiterung (`scripts.video`). */
  id: string;
  /** Schlüssel für `t()`. */
  label: string;
  icon: Icon;
  /** Der Teil der Adresse nach `/scripts/<id>/`. */
  path: string;
  /** Nur für diese Sorten; ohne Angabe für alle. */
  kinds?: ('phone' | 'video')[];
}

const extraModes: ScriptMode[] = [];

export function registerScriptMode(mode: ScriptMode): void {
  if (!extraModes.some((m) => m.id === mode.id && m.path === mode.path)) extraModes.push(mode);
}

/** Die Modi der Erweiterungen, die gerade an sind. */
export function extensionModes(kind: 'phone' | 'video'): ScriptMode[] {
  return extraModes.filter((m) => modules.isAvailable(m.id) && (!m.kinds || m.kinds.includes(kind)));
}

/**
 * Die Modi eines Skripts für die Seitenleiste (`ScriptLayout`).
 *
 * `chainUnlocked`: die Kette ist frei, sobald der erste Abschnitt sicher genug
 * sitzt - nicht dasselbe wie gemeistert, sie beginnt lange davor. Ein
 * Videoskript wird vorgetragen: keine Kette, kein Gegenüber.
 */
export function scriptModes(scriptId: string, chainUnlocked: boolean, kind: 'phone' | 'video'): SideItem[] {
  const base = `/scripts/${scriptId}`;
  const all: (SideItem & { phoneOnly?: boolean })[] = [
    { id: 'overview', label: t('scripts.mode.overview'), href: base, icon: BookOpen },
    { id: 'practice', label: t('scripts.mode.practice'), href: `${base}/practice`, icon: Keyboard },
    { id: 'audio-practice', label: t('scripts.mode.audio'), href: `${base}/audio-practice`, icon: Mic },
    { id: 'conversation', label: t('scripts.mode.conversation'), href: `${base}/conversation`, icon: MessagesSquare, phoneOnly: true },
    {
      id: 'master-practice', label: t('scripts.mode.chain'), href: `${base}/master-practice`, icon: Trophy,
      phoneOnly: true, locked: !chainUnlocked, lockedHint: t('scripts.mode.chainLocked')
    },
    // Die Modi der Erweiterungen vor „Bearbeiten“ - der bleibt der letzte.
    ...extensionModes(kind).map((m) => ({ id: m.path, label: t(m.label), href: `${base}/${m.path}`, icon: m.icon })),
    { id: 'edit', label: t('scripts.mode.edit'), href: `${base}/edit`, icon: Pencil }
  ];
  return all.filter((item) => kind !== 'video' || !item.phoneOnly);
}

/** Welcher Modus zum Pfad gehört; `null` für Seiten ohne eigenen Eintrag. */
export function activeMode(items: SideItem[], scriptId: string, pathname: string): string | null {
  const base = `/scripts/${scriptId}`;
  if (pathname === base) return 'overview';
  return items.find((item) => item.id !== 'overview' && pathname.startsWith(item.href))?.id ?? null;
}
