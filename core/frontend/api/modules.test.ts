import { describe, expect, it } from 'vitest';
import { enabledIds, type ManagedModule } from './modules';

function mod(name: string, extra: Partial<ManagedModule> = {}): ManagedModule {
  return {
    name, label: name, version: '0.1.0', requires_core: '>=1.0', kind: 'app', depends_on: [], required_by: [],
    permissions: [], enabled: true, removable: true, groups: [], allowed: true, extensions: [], schedules: [], ...extra
  };
}

describe('enabledIds', () => {
  it('lässt abgeschaltete und nicht freigegebene Module weg, samt ihren Erweiterungen', () => {
    const list = [
      mod('crm', { extensions: [{ id: 'crm.talk', name: 'talk', label: 'Talk', version: '0.1.0', enabled: true }] }),
      mod('aus', { enabled: false }),
      mod('gesperrt', { allowed: false, groups: ['vertrieb'], extensions: [{ id: 'gesperrt.x', name: 'x', label: 'X', version: '0.1.0', enabled: true }] })
    ];
    expect(enabledIds(list)).toEqual(['crm', 'crm.talk']);
  });
});
