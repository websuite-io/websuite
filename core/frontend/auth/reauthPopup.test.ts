import { describe, expect, it } from 'vitest';
import { REAUTH_CHANNEL, acceptReauthMessage, safeReturnPath } from './reauthPopup';

describe('Erneut anmelden im Popup', () => {
  it('nimmt nur die Antwort des eigenen Versuchs', () => {
    expect(acceptReauthMessage({ type: REAUTH_CHANNEL, id: 'a1', ok: true }, 'a1')).toEqual({ ok: true, error: '' });
    expect(acceptReauthMessage({ type: REAUTH_CHANNEL, id: 'a1', ok: false, error: 'konto' }, 'a1')).toEqual({
      ok: false,
      error: 'konto'
    });
    expect(acceptReauthMessage({ type: REAUTH_CHANNEL, id: 'b2', ok: true }, 'a1')).toBeNull();
    expect(acceptReauthMessage({ type: 'anderes', id: 'a1', ok: true }, 'a1')).toBeNull();
    expect(acceptReauthMessage({ type: REAUTH_CHANNEL, id: 'a1', ok: 'true' }, 'a1')).toEqual({ ok: false, error: '' });
    expect(acceptReauthMessage('ok', 'a1')).toBeNull();
    expect(acceptReauthMessage({ type: REAUTH_CHANNEL, id: '', ok: true }, '')).toBeNull();
  });

  it('geht ohne Popup nur auf Pfade dieser App zurück', () => {
    expect(safeReturnPath('/settings?tab=ueber')).toBe('/settings?tab=ueber');
    expect(safeReturnPath('//boese.example')).toBe('/');
    expect(safeReturnPath('https://boese.example')).toBe('/');
    expect(safeReturnPath('/\\boese.example')).toBe('/');
    expect(safeReturnPath(null)).toBe('/');
  });
});
