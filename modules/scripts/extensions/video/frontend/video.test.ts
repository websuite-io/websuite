import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { extensionModes } from '#modules/scripts/public/index.ts';
import { register } from './extension';
import {
  actionForKey,
  clampWpm,
  DEFAULT_SETTINGS,
  MAX_FONT,
  MAX_WPM,
  MIN_WPM,
  pageTakesKey,
  pixelsPerSecond,
  readSettings,
  readingSeconds
} from './teleprompter';

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

/** Aus heißt aus (`scripts.video`): ohne die Erweiterung kein Modus am Skript, und die Hülle sperrt die Seite. */
describe('scripts.video - aus heißt aus', () => {
  it('an: der Modus „Teleprompter“ steht am Skript, die Seite gehört der Erweiterung', () => {
    modules.setAvailable(['scripts', 'scripts.video']);
    expect(extensionModes('phone').map((m) => [m.id, m.path])).toEqual([['scripts.video', 'video']]);
    expect(extensionModes('video').map((m) => m.path)).toEqual(['video']);
    expect(modules.activeExtension('/scripts/s1/video')?.id).toBe('scripts.video');
  });

  it('aus: kein Modus, und die Seite gilt als ausgeschaltet', () => {
    modules.setAvailable(['scripts']);
    expect(extensionModes('phone')).toEqual([]);
    expect(modules.isAvailable('scripts.video')).toBe(false);
    // Die Hülle zeigt „ausgeschaltet“ statt der Seite, solange die Erweiterung aus ist.
    expect(modules.activeExtension('/scripts/s1/video')?.id).toBe('scripts.video');
    expect(modules.activeExtension('/scripts/s1/practice')).toBeNull();
  });
});

describe('Teleprompter', () => {
  it('rollt die ganze Höhe in der Zeit, die die Wörter beim Tempo brauchen', () => {
    // 130 Wörter bei 130 Wörtern je Minute: 60 s für 1200 px.
    expect(pixelsPerSecond(1200, 130, 130)).toBeCloseTo(20);
    expect(pixelsPerSecond(1200, 130, 65)).toBeCloseTo(10);
    // Unter der Grenze gilt die Grenze.
    expect(pixelsPerSecond(1200, 130, 5)).toBeCloseTo(1200 / ((130 / MIN_WPM) * 60));
    expect(pixelsPerSecond(0, 100, 130)).toBe(0);
    expect(pixelsPerSecond(500, 0, 130)).toBe(0);
    expect(readingSeconds(260, 130)).toBe(120);
  });

  it('hält Tempo und Schrift in den Grenzen und liest kaputte Einstellungen als Vorgabe', () => {
    expect(clampWpm(10)).toBe(MIN_WPM);
    expect(clampWpm(999)).toBe(MAX_WPM);
    expect(readSettings('{"wpm": 1000, "fontSize": 500, "mirror": true}')).toEqual({ wpm: MAX_WPM, fontSize: MAX_FONT, mirror: true });
    expect(readSettings('kaputt')).toEqual(DEFAULT_SETTINGS);
    expect(readSettings(null)).toEqual(DEFAULT_SETTINGS);
    expect(readSettings('{"mirror": "ja"}').mirror).toBe(false);
  });

  it('bedient sich mit Leertaste und Pfeilen - nicht in Feldern, Knöpfen und Reglern', () => {
    expect(actionForKey(' ')).toBe('toggle');
    expect(actionForKey('ArrowUp')).toBe('faster');
    expect(actionForKey('ArrowDown')).toBe('slower');
    expect(actionForKey('ArrowLeft')).toBe('back');
    expect(actionForKey('ArrowRight')).toBe('forward');
    expect(actionForKey('Home')).toBe('start');
    expect(actionForKey('m')).toBe('mirror');
    expect(actionForKey('x')).toBeNull();
    const el = (tagName: string, role = '') => ({ tagName, getAttribute: (n: string) => (n === 'role' ? role : null) });
    expect(pageTakesKey(el('DIV'))).toBe(true);
    expect(pageTakesKey(el('BUTTON'))).toBe(false);
    expect(pageTakesKey(el('INPUT'))).toBe(false);
    expect(pageTakesKey(el('SPAN', 'slider'))).toBe(false);
    expect(pageTakesKey({ tagName: 'DIV', isContentEditable: true })).toBe(false);
    expect(pageTakesKey(null)).toBe(true);
  });
});
