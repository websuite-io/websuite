import { describe, expect, it } from 'vitest';

/**
 * Die Texte aller echten Module und Erweiterungen - jeder Schluessel unter der Kennung seines
 * Eigentuemers (`crm.…`, `tickets.nextcloud_deck.…`), wie die Registry es beim Start verlangt
 * (`withModule` in `registry.ts`). Ein Verstoss liess die App einmal leer starten; hier faellt er
 * beim Testen auf. Die Kennung folgt dem Ordner: `modules/<modul>/` bzw.
 * `modules/<modul>/extensions/<name>/` → `<modul>.<name>`.
 */
type Messages = { de: Record<string, string>; en?: Record<string, string> };
// Zwei Aufrufe, keine Liste: mit einer Liste von Mustern griff hier nur das erste, und die Texte
// der Erweiterungen blieben ungeprueft (so zwei Erweiterungen des CRM, die nicht starteten).
const MESSAGES = {
  ...import.meta.glob<Messages>('/modules/*/frontend/messages.ts', { eager: true }),
  ...import.meta.glob<Messages>('/modules/*/extensions/*/frontend/messages.ts', { eager: true }),
  // Die Erweiterungen des Core: `core/extensions/<name>/` → `core.<name>`.
  ...import.meta.glob<Messages>('/core/extensions/*/frontend/messages.ts', { eager: true }),
  // Die Erweiterungen der Produkte: `products/<p>/extensions/<name>/` → `<p>.<name>`.
  ...import.meta.glob<Messages>('/products/*/extensions/*/frontend/messages.ts', { eager: true })
};

function owner(path: string): string {
  const own = path.match(/^\/core\/extensions\/([^/]+)\//);
  if (own) return `core.${own[1]}`;
  const fromProduct = path.match(/^\/products\/([^/]+)\/extensions\/([^/]+)\//);
  if (fromProduct) return `${fromProduct[1]}.${fromProduct[2]}`;
  const extension = path.match(/^\/modules\/([^/]+)\/extensions\/([^/]+)\//);
  if (extension) return `${extension[1]}.${extension[2]}`;
  return path.match(/^\/modules\/([^/]+)\//)![1];
}

describe('die Texte der echten Module', () => {
  it('stehen alle unter der Kennung ihres Moduls', () => {
    // Ohne Module (Produkt `starter`) bleiben die des Core - die Muster greifen trotzdem alle.
    expect(Object.keys(MESSAGES).length).toBeGreaterThan(2);
    expect(Object.keys(MESSAGES).some((path) => path.startsWith('/core/extensions/'))).toBe(true);
    const fremd: string[] = [];
    for (const [path, messages] of Object.entries(MESSAGES)) {
      const id = owner(path);
      for (const texts of [messages.de, messages.en ?? {}]) {
        for (const key of Object.keys(texts)) if (!key.startsWith(id + '.')) fremd.push(`${path}: ${key}`);
      }
    }
    expect(fremd).toEqual([]);
  });
});
