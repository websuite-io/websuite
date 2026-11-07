import { afterEach, describe, expect, it } from 'vitest';
import { Video } from '@lucide/svelte';
import { modules } from '#core/shell/registry.svelte.ts';
import { activeMode, registerScriptMode, scriptModes } from './scriptModes';

afterEach(() => modules.setAvailable(null));

/** Der Platz für Modi von Erweiterungen (1.0): vor „Bearbeiten“, nur solange die Erweiterung an ist. */
describe('scriptModes', () => {
  registerScriptMode({ id: 'scripts.probe', label: 'scripts.probe', icon: Video, path: 'probe', kinds: ['video'] });

  it('hängt Modi eingeschalteter Erweiterungen vor „Bearbeiten“ an - nur für ihre Sorte', () => {
    modules.setAvailable(['scripts', 'scripts.probe']);
    const ids = scriptModes('s1', false, 'video').map((m) => m.id);
    expect(ids.slice(-2)).toEqual(['probe', 'edit']);
    expect(scriptModes('s1', false, 'phone').map((m) => m.id)).not.toContain('probe');
    const items = scriptModes('s1', false, 'video');
    expect(activeMode(items, 's1', '/scripts/s1/probe')).toBe('probe');
  });

  it('ohne die Erweiterung fehlt der Modus', () => {
    modules.setAvailable(['scripts']);
    expect(scriptModes('s1', false, 'video').map((m) => m.id)).not.toContain('probe');
  });
});
