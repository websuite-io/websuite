import { describe, expect, it } from 'vitest';
import { collectOnboardingSteps, OnboardingRegistryError, stepsFor } from './onboarding';

const crm = {
  id: 'crm',
  onboarding: [
    { id: 'crm.organisation', title: 'a', href: '/crm', practice: true, order: 20 },
    { id: 'crm.einstellungen', title: 'b', href: '/crm/einstellungen', admin: true, order: 40 },
    { id: 'crm.import', title: 'c', href: '/crm/import', right: 'crm.import', order: 10 }
  ]
};
const gespraeche = { id: 'crm.gespraeche', onboarding: [{ id: 'crm.gespraeche.notiz', title: 'd', href: '/crm', order: 30 }] };

describe('Onboarding je Modul', () => {
  it('sammelt die Schritte, sortiert und ordnet Erweiterungen ihrem Modul zu', () => {
    const steps = collectOnboardingSteps([crm, gespraeche]);
    expect(steps.map((s) => s.id)).toEqual(['crm.import', 'crm.organisation', 'crm.gespraeche.notiz', 'crm.einstellungen']);
    expect(steps.find((s) => s.id === 'crm.gespraeche.notiz')).toMatchObject({ module: 'crm', owner: 'crm.gespraeche' });
  });

  it('lehnt fremde und doppelte Kennungen ab', () => {
    expect(() => collectOnboardingSteps([{ id: 'crm', onboarding: [{ id: 'tickets.x', title: '', href: '/' }] }])).toThrow(OnboardingRegistryError);
    expect(() => collectOnboardingSteps([{ id: 'crm', onboarding: [{ id: 'crm.Gross', title: '', href: '/' }] }])).toThrow(OnboardingRegistryError);
    expect(() => collectOnboardingSteps([crm, { id: 'crm', onboarding: [crm.onboarding[0]] }])).toThrow(/schon angemeldet/);
  });

  it('zeigt jedem nur, was seine Rechte erlauben - Administratoren alles', () => {
    const steps = collectOnboardingSteps([crm]);
    expect(stepsFor(steps, { is_staff: true })).toHaveLength(3);
    expect(stepsFor(steps, { rights: [] }).map((s) => s.id)).toEqual(['crm.organisation']);
    expect(stepsFor(steps, { rights: ['crm.import'] }).map((s) => s.id)).toEqual(['crm.import', 'crm.organisation']);
    expect(stepsFor(steps, null)).toEqual([]);
  });
});
