import { describe, expect, it } from 'vitest';
import { restoreAppTab, tabKey } from './appTab';

describe('tabKey', () => {
  it('kennt das Dashboard, die Einstellungen und Apps', () => {
    expect(tabKey('/', null)).toBe('dashboard');
    expect(tabKey('/dashboard', 'dashboard')).toBe('dashboard');
    expect(tabKey('/settings', null)).toBe('settings');
    expect(tabKey('/settings/module', null)).toBe('settings');
    expect(tabKey('/kpi/neu', 'kpi')).toBe('kpi');
    expect(tabKey('/daten', null)).toBe('daten');
    expect(tabKey('/daten/fahrzeuge/1', null)).toBe('daten');
  });

  it('verwechselt keine ähnlichen Pfade', () => {
    expect(tabKey('/dashboards', 'x')).toBe('x');
    expect(tabKey('/settingsfoo', null)).toBeNull();
    expect(tabKey('/datenschutz', null)).toBeNull();
  });
});

describe('restoreAppTab', () => {
  it('bringt eine gemerkte App zurück', () => {
    expect(restoreAppTab({ key: 'kpi', href: '/kpi/neu?x=1' })).toEqual({ key: 'kpi', href: '/kpi/neu?x=1' });
  });

  it('nimmt nur Pfade der App', () => {
    expect(restoreAppTab({ key: 'kpi', href: '//boese.example/x' })).toBeNull();
    expect(restoreAppTab({ key: 'kpi', href: 'https://boese.example' })).toBeNull();
    expect(restoreAppTab({ key: 'kpi', href: 'javascript:alert(1)' })).toBeNull();
    expect(restoreAppTab({ key: 'kpi', href: '/\\boese.example' })).toBeNull();
  });

  it('übersteht Unsinn', () => {
    expect(restoreAppTab(null)).toBeNull();
    expect(restoreAppTab('kpi')).toBeNull();
    expect(restoreAppTab({ key: 'dashboard', href: '/dashboard' })).toBeNull();
  });
});
