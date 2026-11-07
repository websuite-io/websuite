/**
 * Wie Markdown im Chat aussieht - über `baseTheme="shadcn"` von `svelte-streamdown` gelegt.
 *
 * Nur Tokens (`bg-muted`, `text-muted-foreground` …), keine Paletten. Die Klassen stehen hier im
 * Modul, damit Tailwind sie findet - was nur im Paket unter `node_modules/` steht, sieht es nicht.
 * Überschriften bleiben klein: im Chat ist eine Antwort Text, keine Seite.
 */
export const THEME = {
  h1: { base: 'mt-3 mb-1 first:mt-0 text-base font-semibold' },
  h2: { base: 'mt-3 mb-1 text-base font-semibold' },
  h3: { base: 'mt-3 mb-1 text-sm font-semibold' },
  h4: { base: 'mt-3 mb-1 text-sm font-semibold' },
  h5: { base: 'mt-3 mb-1 text-sm font-medium' },
  h6: { base: 'mt-3 mb-1 text-sm font-medium' },
  paragraph: { base: 'my-2 text-foreground first:mt-0 last:mb-0' },
  ul: { base: 'my-2 ml-0 list-outside list-disc pl-5' },
  ol: { base: 'my-2 ml-0 list-outside list-decimal pl-5' },
  li: { base: 'py-0.5' },
  code: {
    base: 'my-2 rounded-md border border-border',
    container: 'bg-muted/40 p-2 text-xs',
    header: 'bg-muted/60 px-2 py-1 text-xs text-muted-foreground',
    pre: 'bg-transparent'
  },
  codespan: { base: 'rounded bg-muted px-1 py-0.5 font-mono text-[0.85em]' },
  blockquote: { base: 'my-2 border-l-2 border-border pl-3 not-italic text-muted-foreground' },
  table: { base: 'my-2 rounded-md border border-border' },
  td: { base: 'min-w-0 px-3 py-2' },
  th: { base: 'min-w-0 px-3 py-2 font-medium' },
  hr: { base: 'my-3 border-border' },
  components: { button: 'size-6 rounded-md text-muted-foreground hover:bg-muted hover:text-foreground' }
};
