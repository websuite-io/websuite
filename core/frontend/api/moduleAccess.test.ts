import { describe, expect, it } from 'vitest';
import { accessGroups, accessMode } from './modules';

describe('Freigabe eines Moduls', () => {
  it('liest die Vorgabe des Moduls, wenn nichts eingetragen ist', () => {
    expect(accessMode({ groups: [], access: 'all' })).toBe('all');
    expect(accessMode({ groups: [], access: 'admin' })).toBe('admin');
    expect(accessMode({ groups: [] })).toBe('all');
  });

  it('liest Merker und Gruppen', () => {
    expect(accessMode({ groups: ['*'], access: 'admin' })).toBe('all');
    expect(accessMode({ groups: ['@admin'], access: 'all' })).toBe('admin');
    expect(accessMode({ groups: ['vertrieb'], access: 'admin' })).toBe('groups');
  });

  it('speichert die Vorgabe leer, alles andere ausdrücklich', () => {
    expect(accessGroups('admin', [], 'admin')).toEqual([]);
    expect(accessGroups('all', [], 'admin')).toEqual(['*']);
    expect(accessGroups('admin', [], 'all')).toEqual(['@admin']);
    expect(accessGroups('all', [], 'all')).toEqual([]);
    expect(accessGroups('groups', ['vertrieb'], 'admin')).toEqual(['vertrieb']);
  });
});
