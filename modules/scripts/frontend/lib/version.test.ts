import { describe, it, expect } from 'vitest';
import {
  compareVersions,
  detectVersion,
  formatVersion,
  nextVersion,
  stripVersion,
  titleWithVersion
} from './version';

/**
 * Die Versionsnummer steht im Word-Titel, weil sie dort gepflegt wird. Liest
 * die Erkennung sie falsch, legt jeder Import eine Version an, die niemand
 * gemeint hat - und die Liste der Runden wird unbrauchbar.
 */

describe('detectVersion', () => {
  it('liest die Schreibweise der Vorlagen', () => {
    expect(detectVersion('Beispiel-Skript - V1.2 (beta)')).toBe('1.2-beta');
  });

  it('liest kleingeschriebene Vorabversionen mit Bindestrich', () => {
    expect(detectVersion('Entscheider-Script v1.7.5-alpha')).toBe('1.7.5-alpha');
  });

  it('liest das Wort "Version" aus', () => {
    expect(detectVersion('Gatekeeper Version 2')).toBe('2');
  });

  it('meldet nichts, wo nichts steht', () => {
    expect(detectVersion('Entscheider-Script')).toBeUndefined();
    expect(detectVersion('')).toBeUndefined();
  });

  it('verwechselt keine Dateinummer mit einer Version', () => {
    // "2 Entscheider-Script" ist die Nummer im Ordner, nicht die Version.
    expect(detectVersion('2 Entscheider-Script')).toBeUndefined();
  });
});

describe('stripVersion', () => {
  it('nimmt das Trennzeichen mit', () => {
    expect(stripVersion('Beispiel-Skript - V1.2 (beta)')).toBe('Beispiel-Skript');
  });

  it('lässt einen Titel ohne Version unberührt', () => {
    expect(stripVersion('Entscheider-Script')).toBe('Entscheider-Script');
  });
});

describe('formatVersion', () => {
  it('schreibt zurück, wie Word es zeigt', () => {
    expect(formatVersion('1.2-beta')).toBe('V1.2 (beta)');
    expect(formatVersion('2')).toBe('V2');
    expect(formatVersion(null)).toBe('');
  });

  it('setzt Titel und Version wieder zusammen', () => {
    expect(titleWithVersion('Beispiel-Skript - V1.2 (beta)', '1.3')).toBe('Beispiel-Skript - V1.3');
  });
});

describe('compareVersions', () => {
  it('sortiert Vorabversionen vor die fertige', () => {
    const sorted = ['2', '1.0', '1.7.5', '1.0-rc', '1.0-beta', '1.7.5-alpha', '1.0-alpha'].sort(
      compareVersions
    );

    expect(sorted).toEqual(['1.0-alpha', '1.0-beta', '1.0-rc', '1.0', '1.7.5-alpha', '1.7.5', '2']);
  });

  it('vergleicht stellenweise, nicht als Text', () => {
    // Als Text wäre "1.10" kleiner als "1.9".
    expect(compareVersions('1.10', '1.9')).toBeGreaterThan(0);
  });
});

describe('nextVersion', () => {
  it('schlägt für das erste Skript 1.0 vor', () => {
    expect(nextVersion([])).toBe('1.0');
  });

  it('macht aus einer Vorabversion die fertige', () => {
    expect(nextVersion(['1.2-beta'])).toBe('1.2');
  });

  it('zählt sonst die letzte Stelle hoch', () => {
    expect(nextVersion(['1.0', '1.2', '1.1'])).toBe('1.3');
  });
});
