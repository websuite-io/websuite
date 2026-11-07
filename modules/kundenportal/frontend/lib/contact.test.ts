import { describe, expect, it } from 'vitest';
import { contactLinks, draftCard, initials } from './contact';

describe('Ansprechpartner im Portal', () => {
  it('Initialen aus Vor- und Nachname', () => {
    expect(initials('Dustin Ludwig')).toBe('DL');
    expect(initials('  Clara  Maria Weiß ')).toBe('CW');
    expect(initials('Support')).toBe('S');
    expect(initials('')).toBe('');
  });

  it('lässt nur passende Links durch', () => {
    expect(
      contactLinks({ tel: 'tel:+49301234567', whatsapp: 'https://wa.me/49301234567?text=Hallo%20%26', mailto: 'mailto:a@example.org' })
    ).toEqual({ tel: 'tel:+49301234567', whatsapp: 'https://wa.me/49301234567?text=Hallo%20%26', mailto: 'mailto:a@example.org' });
    expect(contactLinks({ tel: 'javascript:alert(1)', whatsapp: 'javascript:alert(1)', mailto: 'https://evil.example' })).toEqual({
      tel: undefined,
      whatsapp: undefined,
      mailto: undefined
    });
    expect(contactLinks({ whatsapp: 'https://evil.example/49301234567' }).whatsapp).toBeUndefined();
    // Steuerzeichen bleiben nie im Link - `safeHref` normalisiert die Adresse.
    expect(contactLinks({ whatsapp: 'https://wa.me/4930\n1234567' }).whatsapp).toBe('https://wa.me/49301234567');
    expect(contactLinks({ whatsapp: 'https://wa.me/49301234567?text=a b' }).whatsapp).toBe('https://wa.me/49301234567?text=a%20b');
    expect(contactLinks(null)).toEqual({ tel: undefined, whatsapp: undefined, mailto: undefined });
  });
});

describe('Vorschau im Formular', () => {
  it('baut grob dieselben Links wie der Server', () => {
    const card = draftCard(
      { name: 'Dustin Ludwig', role: 'Geschäftsführer', phone: '030 1234567', whatsapp: '', whatsapp_text: 'Hallo & tschüss', email: 'a@example.org', photo_user_id: null },
      null
    );
    expect(card.links).toEqual({
      tel: 'tel:+49301234567',
      whatsapp: 'https://wa.me/49301234567?text=Hallo%20%26%20tsch%C3%BCss',
      mailto: 'mailto:a@example.org'
    });
    expect(draftCard({ name: 'A', role: '', phone: 'abc', whatsapp: '', whatsapp_text: '', email: 'x', photo_user_id: null }, null).links).toEqual({
      tel: '',
      whatsapp: '',
      mailto: ''
    });
    for (const email of ['a?cc=b@example.org', 'a&body=x@example.org', 'a%0Ab@example.org', 'a#b@example.org']) {
      expect(draftCard({ name: 'A', role: '', phone: '', whatsapp: '', whatsapp_text: '', email, photo_user_id: null }, null).links.mailto).toBe('');
    }
  });
});
