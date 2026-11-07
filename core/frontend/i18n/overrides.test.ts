import { describe, expect, it } from 'vitest';
import { addMessages, language, setTermOverrides, t } from './i18n.svelte.ts';

describe('t() mit eigenen Begriffen', () => {
  it('nimmt den eigenen Text und fällt nach dem Zurücksetzen auf den Katalog zurück', () => {
    addMessages('probe', { de: { 'probe.title': 'Anliegen', 'probe.count': '{count} Anliegen' }, en: { 'probe.title': 'Requests' } });
    language.set('de');
    setTermOverrides({ de: { 'probe.title': 'Tickets', 'probe.count': 'Tickets' } });
    expect(t('probe.title')).toBe('Tickets');
    // Anderer Platzhalter: gilt nicht.
    expect(t('probe.count', { count: 3 })).toBe('3 Anliegen');
    language.set('en');
    expect(t('probe.title')).toBe('Requests');
    language.set('de');
    setTermOverrides({});
    expect(t('probe.title')).toBe('Anliegen');
  });

  it('gilt auch für Texte eines Moduls, das sich erst nach dem Laden anmeldet', () => {
    language.set('de');
    setTermOverrides({ de: { 'spaet.title': 'Neu' } });
    expect(t('spaet.title')).toBe('spaet.title');
    addMessages('spaet', { de: { 'spaet.title': 'Alt' } });
    expect(t('spaet.title')).toBe('Neu');
    setTermOverrides({});
  });
});
