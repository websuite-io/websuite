import { beforeEach, describe, expect, it, vi } from 'vitest';

const goto = vi.fn();
vi.mock('$app/navigation', () => ({ goto: (href: string) => goto(href) }));

const { windowManager } = await import('./windowManager.svelte');

describe('windowManager.openPage', () => {
  beforeEach(() => goto.mockReset());

  it('geht nur zu Pfaden der App', () => {
    windowManager.openPage({ href: '/crm/leads', title: 'CRM' });
    expect(goto).toHaveBeenCalledWith('/crm/leads');
    for (const bad of ['//evil.example', '/\\evil.example', '/\t/evil.example', 'https://evil.example', 'javascript:alert(1)']) {
      goto.mockReset();
      windowManager.openPage({ href: bad, title: 'x' });
      expect(goto).not.toHaveBeenCalled();
    }
  });
});
