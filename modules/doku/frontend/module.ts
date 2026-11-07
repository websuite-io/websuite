import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Doku als App: im App-Menü wie jede andere, die Website unverändert im iFrame
 * (Core 1.3, „Doku in der App“). Ausgeliefert vom Core unter `/docs/`.
 */
export function register(): void {
  modules.register({
    id: 'doku',
    label: 'doku.module.label',
    description: 'doku.description',
    icon: 'BookOpen',
    href: '/doku',
    // Das „?“ oben rechts: die Nutzer-Hilfe der Doku selbst (`docs/module/doku/hilfe.md`).
    help: { '/doku': 'module/doku/hilfe/' },
    order: 95,
    builtin: true,
    // „Mehr“ unter „Neu in …“ öffnet die Seite hier (`?seite=`) - der Core fragt nach diesem Merkmal.
    docsViewer: true,
    messages: { de, en }
  });
}
