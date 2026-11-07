import { describe, expect, it } from 'vitest';
import { render } from 'svelte/server';
import Markdown from './Markdown.svelte';

/**
 * Die Antwort der KI ist fremder Text: ein Bild darin darf die Seite nie laden lassen - auch
 * keines mit einer Adresse, die wie ein Pfad aussieht (`/…`, `//host/…`, `/\host`).
 */
function html(content: string): string {
  return render(Markdown, { props: { content } }).body;
}

describe('Markdown der KI', () => {
  for (const src of ['//evil.example/x', '/api/x', '/\\evil', 'https://evil.example/x']) {
    it(`lädt kein Bild aus ${src}`, () => {
      const out = html(`Vorher ![Beschreibung](${src}) nachher`);
      expect(out).not.toMatch(/<img/i);
      expect(out).not.toMatch(/\ssrc=/i);
      expect(out).toContain('Beschreibung');
    });
  }

  it('zeigt bei einem Bild ohne Alt-Text nur einen Hinweis', () => {
    const out = html('![](//evil.example/x)');
    expect(out).not.toMatch(/<img/i);
    expect(out).not.toMatch(/\ssrc=/i);
    expect(out).toContain('ki.markdown.imageBlocked');
  });

  it('zeigt neben jedem Link sein Ziel - der Text des Links kann täuschen', () => {
    const out = html('Hier [Ihre Rechnung bei firma.de](https://firma.de@evil.example/?d=geheim) ansehen');
    expect(out).toMatch(/<a[^>]+href="https:\/\/firma\.de@evil\.example\/\?d=geheim"/);
    expect(out).toMatch(/data-link-target[^>]*>\(evil\.example\)</);
  });

  it('zeigt bei einem gesperrten Link kein Ziel', () => {
    const out = html('[klick](javascript:alert(1))');
    expect(out).not.toMatch(/<a\s/);
    expect(out).not.toContain('data-link-target');
  });
});
