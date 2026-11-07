import { continuationsFrom, type Continuation, type ScriptTree } from './scriptTree';
import type { ScriptSection } from '#modules/scripts/frontend/types.ts';

/**
 * Die Varianten eines Gesprächs, die das System beim Üben vorgibt.
 *
 * Ein Skript mit Verzweigungen ist nicht ein Gespräch, sondern viele - „Ja,
 * dann Nein, dann Termin", „Agentur, dann Skala, dann Ende". Wer nur den Weg
 * übt, den er selbst anklickt, übt immer denselben.
 *
 * Alle Wege aufzuzählen geht nicht: schon ein Kaltakquise-Skript mit 27
 * Abschnitten hat über 500, weil sich jede Gabel mit jeder späteren
 * multipliziert. Geübt werden muss aber nicht jede Kombination, sondern jede
 * **Antwort** des Kunden. Die Varianten hier sind deshalb eine kleine Menge
 * von Wegen, die zusammen jede Antwort an jeder Gabel mindestens einmal
 * enthalten - der erste ist immer der Weg über die jeweils erste Antwort.
 *
 * Ein Abschnitt kommt in einer Variante höchstens einmal vor; Schleifen („Doch
 * relevant" zurück zur Rückfrage) werden so abgeschnitten, nicht verfolgt.
 */

export interface VariantStep {
  section: ScriptSection;
  /** Was das Gegenüber sagt, bevor dieser Abschnitt kommt - beim ersten leer. */
  answer: string | null;
  /** Die Antwort, über die es hierher ging; null beim ersten und bei „weiter" ohne Zweig. */
  branchId: string | null;
  /** True, wenn an der Stelle davor mehr als eine Antwort möglich war. */
  atFork: boolean;
}

export interface Variant {
  /** Stabil, solange die Antworten dieselben sind - so steht er in `script_runs.variant`. */
  key: string;
  steps: VariantStep[];
  /** Nur die Antworten an echten Gabeln - das, worin sich Varianten unterscheiden. */
  choices: string[];
}

/**
 * Eine Antwort, die niemand ausspricht - der Übergang ohne Gegenüber. Der Import
 * nennt eine Kante ohne Beschriftung „weiter".
 */
export function isSilent(label: string | null | undefined): boolean {
  const text = (label ?? '').trim().toLowerCase();
  return text === '' || text === 'weiter';
}

/** Wohin es von einem Abschnitt geht. Eine Übergabe in ein anderes Skript ist ein Ende. */
function nextFrom(tree: ScriptTree, section: ScriptSection): Continuation[] {
  return section.links_to_script_id ? [] : continuationsFrom(tree, section.id);
}

/** Die Kennung einer Antwort: der Zweig, oder bei einem Skript ohne Zweige der Abschnitt. */
function edgeId(edge: Continuation): string {
  return edge.branchId ?? edge.to.id;
}

/**
 * Der kürzeste Weg von `start` zu einem Abschnitt, der `goal` erfüllt, ohne
 * einen Abschnitt aus `forbid` zu betreten. Null, wenn es keinen gibt.
 */
function shortestPath(
  tree: ScriptTree,
  start: ScriptSection,
  goal: (section: ScriptSection) => boolean,
  forbid: Set<string>
): Continuation[] | null {
  if (goal(start)) return [];
  const previous = new Map<string, { from: string; edge: Continuation }>();
  const visited = new Set<string>([start.id]);
  const queue: ScriptSection[] = [start];

  while (queue.length > 0) {
    const section = queue.shift()!;
    for (const edge of nextFrom(tree, section)) {
      const id = edge.to.id;
      if (visited.has(id) || forbid.has(id)) continue;
      visited.add(id);
      previous.set(id, { from: section.id, edge });
      if (goal(edge.to)) {
        const path: Continuation[] = [];
        let cursor = id;
        while (cursor !== start.id) {
          const step = previous.get(cursor)!;
          path.unshift(step.edge);
          cursor = step.from;
        }
        return path;
      }
      queue.push(edge.to);
    }
  }
  return null;
}

function toVariant(tree: ScriptTree, root: ScriptSection, edges: Continuation[]): Variant {
  const steps: VariantStep[] = [{ section: root, answer: null, branchId: null, atFork: false }];
  let from = root;
  for (const edge of edges) {
    steps.push({
      section: edge.to,
      answer: isSilent(edge.label) ? null : edge.label,
      branchId: edge.branchId,
      atFork: nextFrom(tree, from).length > 1
    });
    from = edge.to;
  }
  return {
    key: [root.id, ...edges.map(edgeId)].join('>'),
    steps,
    choices: steps.filter((step) => step.atFork && step.answer).map((step) => step.answer!)
  };
}

export interface VariantCount {
  count: number;
  /** True, wenn beim Zählen die Grenze erreicht wurde - dann sind es mindestens so viele. */
  capped: boolean;
}

/** Mehr zählt niemand nach; die Grenze schützt vor einem Baum, der explodiert. */
export const VARIANT_COUNT_LIMIT = 100_000;

/**
 * Wie viele verschiedene Gesprächsverläufe ein Skript hat.
 *
 * Ein Verlauf ist ein Weg vom Einstieg bis zu einem Ende - dieselbe Regel wie
 * bei den Übungs-Varianten oben: kein Abschnitt zweimal (eine Schleife wird
 * nicht wiederholt), eine Übergabe in ein anderes Skript ist ein Ende, und ein
 * Weg, der nur noch zurück in die Schleife führt, ist kein Verlauf. Mehrere
 * Antworten zwischen denselben zwei Abschnitten zählen einzeln - der Kunde
 * sagt jeweils etwas anderes.
 *
 * Gezählt, nicht aufgezählt: schon ein Kaltakquise-Skript hat über 500 Wege,
 * und keiner davon muss dafür im Speicher liegen.
 */
export function countVariants(tree: ScriptTree, limit = VARIANT_COUNT_LIMIT): VariantCount {
  const root = tree.rootId ? tree.byId.get(tree.rootId) : undefined;
  if (!root) return { count: 0, capped: false };

  let count = 0;
  const seen = new Set<string>([root.id]);

  const walk = (section: ScriptSection) => {
    if (count >= limit) return;
    const all = nextFrom(tree, section);
    if (all.length === 0) {
      count += 1;
      return;
    }
    for (const next of all) {
      if (seen.has(next.to.id)) continue;
      seen.add(next.to.id);
      walk(next.to);
      seen.delete(next.to.id);
      if (count >= limit) return;
    }
  };

  walk(root);
  return { count: Math.min(count, limit), capped: count >= limit };
}

/** „1", „1.234", „über 100.000". */
export function formatVariantCount(
  value: VariantCount,
  { locale = 'de-DE', over = (n: string) => `über ${n}` }: { locale?: string; over?: (n: string) => string } = {}
): string {
  const number = value.count.toLocaleString(locale);
  return value.capped ? over(number) : number;
}

/** Jede Antwort an einer echten Gabel - das, was geübt sein will. */
export function forkAnswers(tree: ScriptTree): Continuation[] {
  const ordered = [...tree.sections].sort((a, b) => a.section_order - b.section_order);
  return ordered.flatMap((section) => {
    const edges = nextFrom(tree, section);
    return edges.length > 1 ? edges : [];
  });
}

/**
 * Wege, die zusammen jede Antwort abdecken. Der erste folgt immer der ersten
 * Antwort - dem Weg, den der Autor als den üblichen an den Anfang gestellt hat.
 */
export function coveringVariants(tree: ScriptTree): Variant[] {
  const root = tree.rootId ? tree.byId.get(tree.rootId) : undefined;
  if (!root) return [];

  const isEnd = (section: ScriptSection) => nextFrom(tree, section).length === 0;
  const variants: Variant[] = [];
  const keys = new Set<string>();
  const covered = new Set<string>();

  const add = (edges: Continuation[]) => {
    const variant = toVariant(tree, root, edges);
    if (keys.has(variant.key)) return;
    keys.add(variant.key);
    variants.push(variant);
    for (const edge of edges) covered.add(edgeId(edge));
  };

  // Der übliche Weg: immer die erste Antwort, bis zu einem Ende.
  const main: Continuation[] = [];
  const seen = new Set<string>([root.id]);
  let current = root;
  for (;;) {
    const first = nextFrom(tree, current).find((edge) => !seen.has(edge.to.id));
    if (!first) break;
    main.push(first);
    seen.add(first.to.id);
    current = first.to;
  }
  if (isEnd(current)) add(main);
  else {
    const fallback = shortestPath(tree, root, isEnd, new Set());
    if (fallback) add(fallback);
  }

  // Dann für jede noch fehlende Antwort: auf kürzestem Weg hin, durch, und
  // auf kürzestem Weg zu einem Ende.
  for (const answer of forkAnswers(tree)) {
    if (covered.has(edgeId(answer))) continue;
    const from = tree.byId.get(
      tree.branches.find((branch) => branch.id === answer.branchId)?.from_section_id ?? ''
    );
    if (!from) continue;

    const toFrom = shortestPath(tree, root, (s) => s.id === from.id, new Set([answer.to.id]));
    if (!toFrom) continue;
    const used = new Set([root.id, ...toFrom.map((edge) => edge.to.id)]);
    if (used.has(answer.to.id)) continue;
    const onward = shortestPath(tree, answer.to, isEnd, used);
    if (!onward) continue;

    add([...toFrom, answer, ...onward]);
  }

  return variants;
}

/** Die Antworten, über die eine Variante geht. */
function answerIds(key: string): string[] {
  return key.split('>').slice(1);
}

export interface VariantStats {
  count: number;
  /** ISO-Zeit des letzten Durchgangs, oder null. */
  lastAt: string | null;
}

/** Aus den gespeicherten Durchgängen: wie oft und wann zuletzt je Variante. */
export function variantStats(
  runs: { variant?: string | null; completed_at?: string | null }[]
): Map<string, VariantStats> {
  const stats = new Map<string, VariantStats>();
  for (const run of runs) {
    if (!run.variant) continue;
    const entry = stats.get(run.variant) ?? { count: 0, lastAt: null };
    entry.count += 1;
    if (run.completed_at && (!entry.lastAt || run.completed_at > entry.lastAt)) {
      entry.lastAt = run.completed_at;
    }
    stats.set(run.variant, entry);
  }
  return stats;
}

/**
 * Welche Antworten schon in einem geübten Durchgang vorkamen - gleich über
 * welche Variante. So zählt auch ein Weg, der in der heutigen Liste nicht
 * mehr steht, solange seine Antworten noch dieselben sind.
 */
export function practicedAnswers(stats: Map<string, VariantStats>): Set<string> {
  const ids = new Set<string>();
  for (const key of stats.keys()) for (const id of answerIds(key)) ids.add(id);
  return ids;
}

/** Wie viele Antworten an Gabeln schon geübt sind, von wie vielen. */
export function answerCoverage(
  tree: ScriptTree,
  stats: Map<string, VariantStats>
): { practiced: number; total: number } {
  const done = practicedAnswers(stats);
  const all = forkAnswers(tree);
  return { practiced: all.filter((edge) => done.has(edgeId(edge))).length, total: all.length };
}

/** Wie viele Antworten dieser Variante noch nie geübt wurden. */
export function newAnswers(variant: Variant, done: Set<string>): number {
  return variant.steps.filter((step) => step.atFork && step.branchId && !done.has(step.branchId))
    .length;
}

/**
 * Die Variante, die als nächste drankommt: die erste in der Liste, die noch
 * nie geübte Antworten enthält - so beginnt man mit dem üblichen Weg und geht
 * die Liste der Reihe nach durch. Sind alle Antworten geübt, die am seltensten
 * geübte Variante, bei Gleichstand die am längsten nicht geübte. Vorhersehbar
 * mit Absicht, statt dass der Zufall dieselbe zweimal zieht. `skipKey`
 * verhindert dieselbe zweimal hintereinander.
 */
export function nextVariant(
  variants: Variant[],
  stats: Map<string, VariantStats>,
  skipKey?: string
): Variant | null {
  const candidates = variants.length > 1 ? variants.filter((v) => v.key !== skipKey) : variants;
  if (candidates.length === 0) return null;

  const done = practicedAnswers(stats);
  const fresh = candidates.find((variant) => newAnswers(variant, done) > 0);
  if (fresh) return fresh;

  let best: Variant | null = null;
  let bestStats: VariantStats = { count: Infinity, lastAt: null };
  for (const variant of candidates) {
    const own = stats.get(variant.key) ?? { count: 0, lastAt: null };
    const fewer = own.count < bestStats.count;
    const older = own.count === bestStats.count && (own.lastAt ?? '') < (bestStats.lastAt ?? '');
    if (!best || fewer || older) {
      best = variant;
      bestStats = own;
    }
  }
  return best;
}
