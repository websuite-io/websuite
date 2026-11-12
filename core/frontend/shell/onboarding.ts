/**
 * Die ersten Schritte, die ein Modul für das Onboarding anmeldet (`onboarding` im Registry-Eintrag,
 * `docs/roadmap/v1-3-8/onboarding.md`) - etwa im CRM „Einen Kunden anlegen“.
 *
 * Der Core kennt keinen Schritt; er sammelt und filtert nur. Die Checkliste selbst zeigt die Erweiterung
 * `core.onboarding`. Die Rechte filtern nur die Anzeige - ob gespeichert werden darf, entscheidet die API.
 */
export interface OnboardingStepDefinition {
  /** Unter der Kennung des Eintrags: `crm.kunde-anlegen`, bei einer Erweiterung `crm.gespraeche.notiz`. */
  id: string;
  /** Titel - ein Textschlüssel, gezeigt über `t()`. */
  title: string;
  /** Ein Satz für den Tooltip (Textschlüssel) - die Erklärung steht dort, nicht als Absatz. */
  hint?: string;
  /** Wohin „Los“ führt. */
  href: string;
  /**
   * Was dort hervorgehoben wird: der Wert von `data-onboarding` an einem Element der Seite (`crm.neu` am Knopf
   * „Neu“). Fehlt es auf der Seite, wird nichts hervorgehoben.
   */
  target?: string;
  /** Nur wer dieses Recht hat (`register_right`), sieht den Schritt. Administratoren sehen alles. */
  right?: string;
  /** Nur Administratoren. */
  admin?: boolean;
  /** Der Schritt legt Daten an - er lässt sich üben, ohne dass etwas gespeichert wird. */
  practice?: boolean;
  /** Man hakt ihn selbst ab („gelesen“) - sonst meldet das Modul ihn nach dem Speichern. */
  manual?: boolean;
  /** Eine Lektion im Learn-Modul (`<kurs>/<lektion>`), wenn es da ist. */
  learn?: string;
  /** Kleiner steht früher. Gleichstand: Reihenfolge der Anmeldung. */
  order?: number;
}

export interface RegisteredOnboardingStep extends OnboardingStepDefinition {
  /** Das Modul, zu dem die Checkliste gehört (erster Teil der Kennung): `crm`. */
  module: string;
  /** Wer ihn angemeldet hat: `crm` oder `crm.gespraeche`. */
  owner: string;
}

export class OnboardingRegistryError extends Error {}

/** Alle Schritte der Einträge, geprüft und sortiert. */
export function collectOnboardingSteps(
  entries: { id: string; onboarding?: OnboardingStepDefinition[] }[]
): RegisteredOnboardingStep[] {
  const seen = new Set<string>();
  const out: RegisteredOnboardingStep[] = [];
  for (const entry of entries) {
    for (const step of entry.onboarding ?? []) {
      if (!step.id.startsWith(`${entry.id}.`) || !/^[a-z0-9_-]+(\.[a-z0-9_-]+)+$/.test(step.id)) {
        throw new OnboardingRegistryError(`Der Schritt "${step.id}" gehört nicht unter "${entry.id}.".`);
      }
      if (seen.has(step.id)) throw new OnboardingRegistryError(`Der Schritt "${step.id}" ist schon angemeldet.`);
      seen.add(step.id);
      out.push({ ...step, module: entry.id.split('.')[0], owner: entry.id });
    }
  }
  return out.sort((a, b) => (a.order ?? 100) - (b.order ?? 100));
}

/** Was dieses Konto sehen darf: Administratoren alles, sonst nach `right` und ohne `admin`. */
export function stepsFor(
  steps: RegisteredOnboardingStep[],
  user: { is_staff?: boolean; rights?: string[] } | null | undefined
): RegisteredOnboardingStep[] {
  if (!user) return [];
  if (user.is_staff) return steps;
  const rights = new Set(user.rights ?? []);
  return steps.filter((s) => !s.admin && (!s.right || rights.has(s.right)));
}
