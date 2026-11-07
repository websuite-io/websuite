import { describe, expect, it } from 'vitest';
import { cleanCode, isCompleteCode, isPortalLogin, loginPath, secondsLeft } from './portalLogin';

describe('Anmelden im Portal', () => {
  it('meldet unter ?portal und auf der Portal-Adresse in zwei Schritten an, unter ?team nie', () => {
    expect(isPortalLogin(new URLSearchParams(''), false)).toBe(false);
    expect(isPortalLogin(new URLSearchParams('portal'), false)).toBe(true);
    expect(isPortalLogin(new URLSearchParams(''), true)).toBe(true);
    expect(isPortalLogin(new URLSearchParams('team'), true)).toBe(false);
    expect(isPortalLogin(new URLSearchParams('portal&team'), false)).toBe(false);
  });

  it('schickt aus einem Portal in dessen Anmeldung', () => {
    expect(loginPath('/kundenportal', ['/kundenportal'])).toBe('/login?portal');
    expect(loginPath('/kundenportal/anliegen', ['/kundenportal'])).toBe('/login?portal');
    expect(loginPath('/kundenportalx', ['/kundenportal'])).toBe('/login');
    expect(loginPath('/dashboard', ['/kundenportal'])).toBe('/login');
    expect(loginPath('/', [''])).toBe('/login');
  });

  it('nimmt vom Code nur sechs Ziffern', () => {
    expect(cleanCode('123 456')).toBe('123456');
    expect(cleanCode('12-34-56-78')).toBe('123456');
    expect(cleanCode('abc')).toBe('');
    expect(isCompleteCode('123456')).toBe(true);
    expect(isCompleteCode('12345')).toBe(false);
    expect(isCompleteCode('12345a')).toBe(false);
  });

  it('zählt die Wartezeit bis zum erneuten Senden herunter', () => {
    expect(secondsLeft(0, 60, 0)).toBe(60);
    expect(secondsLeft(0, 60, 59_001)).toBe(1);
    expect(secondsLeft(0, 60, 60_000)).toBe(0);
    expect(secondsLeft(0, 60, 99_000)).toBe(0);
  });
});
