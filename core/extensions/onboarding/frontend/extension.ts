import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Onboarding je Modul - eine Erweiterung des Core (`core.onboarding`, `docs/roadmap/v1-3-8/onboarding.md`):
 * „Erste Schritte“ unten rechts, der Streifen im Übungsmodus und Einstellungen → Mein Konto → Onboarding.
 * Die Schritte melden die Module an (`onboarding` in `register()`). Ist sie aus, fehlt alles davon.
 */
export function register(): void {
  modules.register({
    id: 'core.onboarding',
    label: 'Onboarding',
    description: 'core.onboarding.settings.description',
    icon: 'ListChecks',
    href: '',
    order: 100,
    kind: 'system',
    builtin: true,
    contributions: {
      'core.shell.floating': () => import('./OnboardingLauncher.svelte'),
      'core.shell.banner': () => import('./PracticeBanner.svelte'),
      'core.settings.onboarding': () => import('./OnboardingSettings.svelte')
    },
    messages: { de, en }
  });
}
