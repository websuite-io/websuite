import { cn } from '#core/design/utils.ts';

/**
 * Klassen für die Teile, die kein Design ersetzen darf (Core 1.3.12, `docs/roadmap/v1-3-12/design-pakete.md`):
 * Sperre „Lizenz einrichten“, gesperrtes Modul, Abzeichen der Edition, Links zu Lizenz und Quelltext.
 *
 * Diese Teile bauen auf keinem Baustein aus `#design/…` auf, sondern auf eigenem Markup mit diesen Klassen - sie
 * folgen nur den Tokens. So kann ein Design sie nicht aus Versehen weglassen oder umschreiben. Die Klassen sind eine
 * Abschrift von `ui/alert`, `ui/button` und `ui/badge` aus `core/designs/standard/`, damit es heute gleich aussieht;
 * `check-layers.mjs` prüft, dass die geschützten Dateien nichts aus `#design/…` laden.
 */

/** Ein Hinweis in der Zustandsfarbe „Warnung“ - wie `ui/alert` mit `variant="warning"`, mit Symbol. */
export const NOTICE =
  'relative grid w-full grid-cols-[auto_1fr] gap-x-2 gap-y-0.5 rounded-lg border border-warning-border bg-warning-subtle px-2.5 py-2 text-left text-sm text-warning-subtle-foreground *:[svg]:row-span-2 *:[svg]:size-4 *:[svg]:translate-y-0.5 *:[svg]:text-current';
export const NOTICE_TITLE = 'col-start-2 font-medium';
export const NOTICE_TEXT = 'col-start-2 text-sm text-balance text-warning-subtle-foreground/90 md:text-pretty';

const ACTION_BASE =
  'inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-lg border border-transparent bg-clip-padding text-sm font-medium transition-all outline-none select-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 active:translate-y-px [&_svg]:pointer-events-none [&_svg]:shrink-0';
const ACTION_VARIANT = {
  default: 'bg-primary text-primary-foreground hover:bg-primary-hover',
  outline: 'border-border bg-background hover:bg-muted hover:text-foreground dark:border-input dark:bg-input/30 dark:hover:bg-input/50'
};
const ACTION_SIZE = {
  default: 'h-9 gap-1.5 px-3.5',
  sm: 'h-8 gap-1 rounded-[min(var(--radius-md),12px)] px-3 text-[0.8rem]'
};

/** Ein Link oder Knopf wie `ui/button`. */
export function action(variant: keyof typeof ACTION_VARIANT = 'default', size: keyof typeof ACTION_SIZE = 'default', extra = ''): string {
  return cn(ACTION_BASE, ACTION_VARIANT[variant], ACTION_SIZE[size], extra);
}

/** Ein Abzeichen mit Rand wie `ui/badge` mit `variant="outline"`. */
export function badge(extra = ''): string {
  return cn(
    'inline-flex h-5 w-fit shrink-0 items-center justify-center gap-1 overflow-hidden whitespace-nowrap rounded-4xl border border-border px-2 py-0.5 text-xs font-medium text-foreground transition-all focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 [a]:hover:bg-muted [a]:hover:text-muted-foreground',
    extra
  );
}
