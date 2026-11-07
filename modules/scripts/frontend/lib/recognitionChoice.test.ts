import { describe, expect, it } from 'vitest';
import { usesLocalRecognition } from './recognitionChoice';

describe('usesLocalRecognition', () => {
  it('nimmt lokal, wenn es so eingestellt ist - auch wenn der Browser mehr könnte', () => {
    expect(usesLocalRecognition('local', true)).toBe(true);
  });
  it('nimmt bei „automatisch" den Browser, wenn er kann', () => {
    expect(usesLocalRecognition('auto', true)).toBe(false);
  });
  it('weicht bei „automatisch" auf lokal aus, wenn der Browser nicht kann', () => {
    expect(usesLocalRecognition('auto', false)).toBe(true);
  });
  it('weicht bei „Web Speech" nicht still aus', () => {
    expect(usesLocalRecognition('webspeech', false)).toBe(false);
  });
});
