import { describe, expect, it, vi } from 'vitest';
import { createFrameCheck } from './frameCheck';

describe('frameCheck', () => {
  it('fragt je Herkunft einmal, auch bei Fenstern zugleich', async () => {
    const send = vi.fn(async () => false);
    const check = createFrameCheck(send);
    const [a, b] = await Promise.all([check('https://seite.example/a'), check('https://seite.example/b')]);
    expect([a, b]).toEqual([false, false]);
    expect(await check('https://seite.example/c')).toBe(false);
    expect(send).toHaveBeenCalledTimes(1);
    await check('https://andere.example/');
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('merkt sich „unbekannt“ nicht', async () => {
    const send = vi.fn(async () => null);
    const check = createFrameCheck(send);
    expect(await check('https://seite.example/')).toBeNull();
    expect(await check('https://seite.example/')).toBeNull();
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('fragt ohne gültige Adresse gar nicht', async () => {
    const send = vi.fn(async () => true);
    const check = createFrameCheck(send);
    for (const url of [undefined, '', 'kein url', 'data:text/html,x']) expect(await check(url)).toBeNull();
    expect(send).not.toHaveBeenCalled();
  });
});
