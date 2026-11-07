import { describe, expect, it } from 'vitest';
import { isPreview, organizationHref } from './preview';

describe('Kundenansicht', () => {
  it('gilt nur für ein Team-Konto mit laufender Vorschau dieses Portals', () => {
    expect(isPreview({ portal: null, preview: ['kundenportal'] })).toBe(true);
    expect(isPreview({ portal: null, preview: [] })).toBe(false);
    expect(isPreview({ portal: null, preview: ['anderes'] })).toBe(false);
    expect(isPreview({ portal: null })).toBe(false);
    expect(isPreview(null)).toBe(false);
    // Ein Portal-Konto ist nie in der Kundenansicht - auch wenn der Server sich irrte.
    expect(isPreview({ portal: { module: 'kundenportal' }, preview: ['kundenportal'] })).toBe(false);
  });

  it('führt zurück zur Organisation im CRM', () => {
    expect(organizationHref('a1b2')).toBe('/crm/organisation/a1b2');
    expect(organizationHref('a/b')).toBe('/crm/organisation/a%2Fb');
    expect(organizationHref(undefined)).toBe('/crm');
  });
});
