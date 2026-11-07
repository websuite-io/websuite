import type { ScriptTree } from '#modules/scripts/frontend/lib/scriptTree.ts';

/**
 * Was eine Antwort oder ein Abschnitt für einen Anruf bedeutet (Skript 0.11).
 *
 * Das Skript kennt das CRM nicht. Es speichert an `ScriptBranch.outcome` und
 * `ScriptSection.outcome` nur einen Schlüssel, und `pathOutcomes` gibt heraus,
 * welche auf dem gegangenen Weg lagen. Was daraus wird - ein Status, ein Termin -,
 * entscheidet das CRM.
 *
 * Der Editor bietet nur diese Schlüssel an. Die Spalte ist trotzdem frei: ein
 * Schlüssel, den es hier (noch) nicht gibt, bleibt stehen und wird weitergegeben.
 * Umbenennen darf man einen Schlüssel deshalb nie, nur einen neuen hinzufügen.
 */
export const OUTCOMES = [
  { value: 'appointment', labelKey: 'scripts.outcome.appointment' },
  { value: 'callback', labelKey: 'scripts.outcome.callback' },
  { value: 'interested', labelKey: 'scripts.outcome.interested' },
  { value: 'not_interested', labelKey: 'scripts.outcome.notInterested' },
  { value: 'wrong_contact', labelKey: 'scripts.outcome.wrongContact' },
  { value: 'won', labelKey: 'scripts.outcome.won' }
] as const;

/** Einer der angebotenen Schlüssel. Gespeichert wird `string` - siehe oben. */
export type OutcomeKey = (typeof OUTCOMES)[number]['value'];

/** Der Textschlüssel für `t()`, oder `null` für leer und unbekannt. */
export function outcomeLabelKey(value: string | null | undefined): string | null {
  return OUTCOMES.find((entry) => entry.value === value)?.labelKey ?? null;
}

/** Eine Bedeutung auf dem Weg, mit dem, woran sie hing. */
export interface PathOutcome {
  outcome: string;
  /** Eine Antwort (`branch`) oder ein Abschnitt (`section`). */
  source: 'branch' | 'section';
  /** Kennung des Zweigs oder des Abschnitts. */
  id: string;
  /** Der wievielte Abschnitt des Wegs - bei einer Antwort der, zu dem sie führt. */
  step: number;
}

/**
 * Die Bedeutungen auf einem gegangenen Weg, in der Reihenfolge des Gesprächs.
 *
 * `path` sind die Kennungen der Abschnitte, so wie die Anrufansicht des CRM sie
 * speichert (`walked.map((s) => s.id)`). Je Schritt kommt erst die Antwort, die
 * dorthin führte, dann der Abschnitt selbst.
 *
 * Der Weg allein sagt nicht immer, welche Antwort es war: zwei Antworten können
 * vom selben Abschnitt zum selben führen („Kein Interesse“ und „Läuft gut so“).
 * Dafür ist `chosenBranchIds` da - je Schritt die `branchId` der gewählten
 * `Continuation`, `chosenBranchIds[i - 1]` für den Schritt von `path[i - 1]` nach
 * `path[i]`. Fehlt sie oder passt sie nicht, gilt die erste passende Antwort in
 * der Reihenfolge der Knöpfe.
 *
 * Nichts wird zusammengefasst: liegt dieselbe Bedeutung zweimal auf dem Weg,
 * steht sie zweimal da. Die letzte ist meist die, die zählt.
 */
export function pathOutcomes(
  tree: ScriptTree,
  path: readonly string[],
  chosenBranchIds?: readonly (string | null | undefined)[]
): PathOutcome[] {
  const found: PathOutcome[] = [];

  path.forEach((sectionId, step) => {
    if (step > 0) {
      const options = (tree.outgoing.get(path[step - 1]) ?? []).filter(
        (branch) => branch.to_section_id === sectionId
      );
      const chosen = chosenBranchIds?.[step - 1];
      const branch = options.find((option) => option.id === chosen) ?? options[0];
      if (branch?.outcome) {
        found.push({ outcome: branch.outcome, source: 'branch', id: branch.id, step });
      }
    }

    const section = tree.byId.get(sectionId);
    if (section?.outcome) {
      found.push({ outcome: section.outcome, source: 'section', id: section.id, step });
    }
  });

  return found;
}
