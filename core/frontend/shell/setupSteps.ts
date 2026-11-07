import type { Component } from 'svelte';

/**
 * Schritte, die ein Modul in die Einrichtung (`/einrichtung`) hängt - etwa
 * libreworkspace: „Mit oder ohne Libre Workspace?".
 *
 * Sie stehen nach Sprache und Lizenz und vor „fertig": erst muss die Lizenz
 * bestätigt sein, sonst wäre alles dahinter gesperrt. Der Core kennt keinen
 * Schritt; er reiht nur ein, was die Module anmelden.
 */
export interface SetupStepDefinition {
  /** Unter der Kennung des Moduls: `libreworkspace.server`. */
  id: string;
  /** Überschrift - ein Textschlüssel, gezeigt über `t()`. */
  title: string;
  /** Kleiner steht früher. Gleichstand: Reihenfolge der Anmeldung. */
  order?: number;
  /** Die Komponente, erst geladen, wenn der Schritt dran ist. */
  load: () => Promise<{ default: Component<SetupStepProps> }>;
}

/** Was ein Schritt bekommt: weiter und zurück. */
export interface SetupStepProps {
  next: () => void;
  back: () => void;
}

export interface RegisteredSetupStep extends SetupStepDefinition {
  module: string;
}

export class SetupStepRegistryError extends Error {}

/** Alle Schritte der Module, geprüft und sortiert. */
export function collectSetupSteps(
  entries: { id: string; setupSteps?: SetupStepDefinition[] }[]
): RegisteredSetupStep[] {
  const seen = new Set<string>();
  const out: RegisteredSetupStep[] = [];
  for (const entry of entries) {
    for (const step of entry.setupSteps ?? []) {
      if (!step.id.startsWith(`${entry.id}.`)) {
        throw new SetupStepRegistryError(
          `Der Schritt "${step.id}" gehört nicht unter "${entry.id}.".`
        );
      }
      if (seen.has(step.id)) {
        throw new SetupStepRegistryError(`Der Schritt "${step.id}" ist schon angemeldet.`);
      }
      seen.add(step.id);
      out.push({ ...step, module: entry.id });
    }
  }
  // `sort` ist stabil: bei gleicher Ordnung bleibt die Reihenfolge der Anmeldung.
  return out.sort((a, b) => (a.order ?? 100) - (b.order ?? 100));
}
