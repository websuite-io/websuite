import { describe, expect, it } from 'vitest';
import { DARK_BELOW, meanLuma } from './imageBrightness';

describe('Helligkeit eines Bildes', () => {
  it('misst Schwarz, Weiss und Grau', () => {
    expect(meanLuma([0, 0, 0, 255, 0, 0, 0, 255])).toBe(0);
    expect(meanLuma([255, 255, 255, 255])).toBeCloseTo(1);
    expect(meanLuma([60, 60, 60, 255])).toBeLessThan(DARK_BELOW);
  });

  it('übergeht durchsichtige Punkte, ein leeres Bild gilt als hell', () => {
    expect(meanLuma([0, 0, 0, 0, 255, 255, 255, 255])).toBeCloseTo(1);
    expect(meanLuma([])).toBeCloseTo(1);
  });
});
