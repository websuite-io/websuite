import { describe, expect, it } from 'vitest';
import { fieldApplies, openTarget, type ConnectionField } from './connections';

describe('Stelle in der App einer Verbindung', () => {
  it('hängt den Pfad an die Adresse samt deren Pfad', () => {
    expect(openTarget('https://n8n.example.org', '/settings/api')).toBe('https://n8n.example.org/settings/api');
    expect(openTarget('https://n8n.example.org/', '/settings/api')).toBe('https://n8n.example.org/settings/api');
    expect(openTarget('https://server.example.org/n8n/', '/settings/api')).toBe('https://server.example.org/n8n/settings/api');
    expect(openTarget('  data.example.org ', '/#/account/tokens')).toBe('https://data.example.org/#/account/tokens');
  });

  it('nur Webadressen', () => {
    expect(openTarget('', '/settings/api')).toBeUndefined();
    expect(openTarget('javascript:alert(1)', '/x')).toBeUndefined();
    expect(openTarget('/einstellungen', '/x')).toBeUndefined();
  });
});

describe('Felder, die nur bei einer Auswahl gelten', () => {
  const fields: ConnectionField[] = [
    { name: 'auth', label: 'a', type: 'select', choices: [{ value: 'bearer', label: 'b' }, { value: 'basic', label: 'c' }] },
    { name: 'user', label: 'u', type: 'text', when: { auth: ['basic'] } },
    { name: 'secret', label: 's', type: 'secret', when: { auth: ['bearer', 'basic'] } }
  ];
  const user = fields[1];
  const secret = fields[2];

  it('zeigt den Benutzer nur bei Basic', () => {
    expect(fieldApplies(user, fields, (name) => (name === 'auth' ? 'basic' : ''))).toBe(true);
    expect(fieldApplies(user, fields, (name) => (name === 'auth' ? 'bearer' : ''))).toBe(false);
  });

  it('nimmt ohne Wert die erste Möglichkeit der Auswahl', () => {
    expect(fieldApplies(secret, fields, () => '')).toBe(true);
    expect(fieldApplies(user, fields, () => '')).toBe(false);
  });
});
