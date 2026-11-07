import { beforeEach, describe, expect, it, vi } from 'vitest';

const loadReleaseStates = vi.fn();
vi.mock('./api', () => ({ loadReleaseStates }));

const { flush, forgetReleaseState, releaseState, requestReleaseState } = await import('./releaseStates.svelte');

/** Der Punkt je Baustein: alle Punkte einer Liste in einer Anfrage, ein Stand gilt eine Weile. */
describe('releaseStates', () => {
  beforeEach(() => loadReleaseStates.mockReset());

  it('sammelt die Anfragen einer Liste in eine', async () => {
    loadReleaseStates.mockResolvedValue({ a: { state: 'waiting', released_at: '2026-10-30', sent_at: null } });
    requestReleaseState('a');
    requestReleaseState('b');
    requestReleaseState('a');
    await flush();
    expect(loadReleaseStates).toHaveBeenCalledTimes(1);
    expect(loadReleaseStates.mock.calls[0][0]).toEqual(['a', 'b']);
    expect(releaseState('a')?.state).toBe('waiting');
    expect(releaseState('b')).toBeNull();
  });

  it('fragt erst nach einer Weile oder nach einer Änderung neu', async () => {
    loadReleaseStates.mockResolvedValue({});
    requestReleaseState('c');
    await flush();
    requestReleaseState('c');
    await flush();
    expect(loadReleaseStates).toHaveBeenCalledTimes(1);
    requestReleaseState('c', Date.now() + 60_000);
    await flush();
    expect(loadReleaseStates).toHaveBeenCalledTimes(2);
    forgetReleaseState('c');
    expect(releaseState('c')).toBeUndefined();
    requestReleaseState('c');
    await flush();
    expect(loadReleaseStates).toHaveBeenCalledTimes(3);
  });
});
