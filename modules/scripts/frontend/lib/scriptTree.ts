import { db } from '#core/api/db.ts';
import type { Script, ScriptSection, ScriptBranch, ScriptOpenAnswer } from '#modules/scripts/frontend/types.ts';

/**
 * A script is a tree of passages connected by the answers the other side can
 * give. A script without any branches is the degenerate case - one chain in
 * `section_order` - so linear scripts need no special handling anywhere.
 */

export interface ScriptTree {
  sections: ScriptSection[];
  branches: ScriptBranch[];
  byId: Map<string, ScriptSection>;
  /** Outgoing branches per node, already in button order. */
  outgoing: Map<string, ScriptBranch[]>;
  rootId: string | null;
  /** True once at least one branch exists. */
  isBranching: boolean;
  /**
   * True once some passage offers a real choice. A chain where every node has
   * exactly one continuation is still linear - nothing to decide - so this is
   * what "branching" should mean wherever behaviour depends on it.
   */
  hasForks: boolean;
}

export function buildTree(
  script: Pick<Script, 'root_section_id'> | null,
  sections: ScriptSection[],
  branches: ScriptBranch[]
): ScriptTree {
  const byId = new Map(sections.map((s) => [s.id, s]));

  const outgoing = new Map<string, ScriptBranch[]>();
  for (const branch of [...branches].sort((a, b) => a.position - b.position)) {
    // A branch whose target was deleted must not produce a dead button.
    if (!byId.has(branch.to_section_id)) continue;
    const list = outgoing.get(branch.from_section_id) ?? [];
    list.push(branch);
    outgoing.set(branch.from_section_id, list);
  }

  const ordered = [...sections].sort((a, b) => a.section_order - b.section_order);
  const explicitRoot = script?.root_section_id && byId.has(script.root_section_id)
    ? script.root_section_id
    : null;

  return {
    sections,
    branches,
    byId,
    outgoing,
    rootId: explicitRoot ?? ordered[0]?.id ?? null,
    isBranching: outgoing.size > 0,
    hasForks: [...outgoing.values()].some((list) => list.length > 1)
  };
}

export function branchesFrom(tree: ScriptTree, sectionId: string | undefined): ScriptBranch[] {
  return sectionId ? (tree.outgoing.get(sectionId) ?? []) : [];
}

/**
 * The passages a run starts with. A branching script begins at the root and
 * grows as branches are chosen; a linear one is handed over whole, which is
 * exactly today's behaviour.
 */
export function initialPath(tree: ScriptTree): ScriptSection[] {
  if (!tree.isBranching) {
    return [...tree.sections].sort((a, b) => a.section_order - b.section_order);
  }
  const root = tree.rootId ? tree.byId.get(tree.rootId) : undefined;
  return root ? [root] : [];
}

export interface Continuation {
  to: ScriptSection;
  label: string;
  branchId: string | null;
  /**
   * Was die Antwort für den Anruf bedeutet (`lib/outcomes.ts`), leer für nichts.
   * Nur die der Antwort selbst - was der Abschnitt dahinter bedeutet, steht an
   * `to.outcome`.
   */
  outcome: string;
}

/**
 * Where a passage can lead, for a mode that shows one passage at a time.
 *
 * Unlike `initialPath`, this also answers for a script without any branches:
 * there the successor is simply the next `section_order`, offered as a single
 * unnamed continuation. So the same walking logic serves both a plain list
 * and a tree.
 */
export function continuationsFrom(tree: ScriptTree, sectionId: string | undefined): Continuation[] {
  if (!sectionId) return [];

  const branches = tree.outgoing.get(sectionId);
  if (branches && branches.length > 0) {
    return branches.flatMap<Continuation>((branch) => {
      const to = tree.byId.get(branch.to_section_id);
      return to ? [{ to, label: branch.label, branchId: branch.id, outcome: branch.outcome ?? '' }] : [];
    });
  }

  // No branches anywhere: fall back to the plain order.
  if (tree.isBranching) return [];

  const ordered = [...tree.sections].sort((a, b) => a.section_order - b.section_order);
  const index = ordered.findIndex((s) => s.id === sectionId);
  const next = index >= 0 ? ordered[index + 1] : undefined;
  return next ? [{ to: next, label: 'weiter', branchId: null, outcome: '' }] : [];
}

/**
 * The first `length` passages of a run, following the tree from the root.
 *
 * Used by the chain exercise, which grows a passage at a time: A, then A+B,
 * then A+B+C. At a fork it takes the first answer - one conversation has to
 * be picked, and the branch order is the author's own ranking. Cycles cannot
 * loop forever because a passage is only ever taken once.
 */
export function leadingPath(tree: ScriptTree, length: number): ScriptSection[] {
  const path: ScriptSection[] = [];
  const seen = new Set<string>();
  let current = tree.rootId ? tree.byId.get(tree.rootId) : undefined;

  while (current && path.length < length && !seen.has(current.id)) {
    seen.add(current.id);
    path.push(current);
    current = continuationsFrom(tree, current.id)[0]?.to;
  }

  return path;
}

/** Nodes that cannot be reached from the root - shown as such in the editor. */
export function unreachableSections(tree: ScriptTree): Set<string> {
  const reachable = new Set<string>();
  const queue = tree.rootId ? [tree.rootId] : [];

  while (queue.length > 0) {
    const id = queue.shift()!;
    if (reachable.has(id)) continue;
    reachable.add(id);
    for (const branch of tree.outgoing.get(id) ?? []) queue.push(branch.to_section_id);
  }

  return new Set(tree.sections.map((s) => s.id).filter((id) => !reachable.has(id)));
}

/** Every script of this user as id and title - for choosing a handover
 *  target, and for naming one when a run reaches it. */
export async function loadScriptTitles(
  userId: string
): Promise<{ id: string; title: string }[]> {
  const { data, error } = await db
    .from('scripts')
    .select('id, title')
    .eq('user_id', userId)
    .order('title', { ascending: true });

  if (error) {
    console.error('[scriptTree] loading script titles failed:', error);
    return [];
  }
  return (data ?? []) as { id: string; title: string }[];
}

export async function loadBranches(scriptId: string): Promise<ScriptBranch[]> {
  const { data, error } = await db
    .from('script_branches')
    .select('*')
    .eq('script_id', scriptId)
    .order('position', { ascending: true });

  if (error) {
    console.error('[scriptTree] loading branches failed:', error);
    return [];
  }
  return (data ?? []) as ScriptBranch[];
}

export async function loadOpenAnswers(scriptId: string): Promise<ScriptOpenAnswer[]> {
  const { data, error } = await db
    .from('script_open_answers')
    .select('*')
    .eq('script_id', scriptId)
    .eq('resolved', false)
    .order('created_at', { ascending: false });

  if (error) {
    console.error('[scriptTree] loading open answers failed:', error);
    return [];
  }
  return (data ?? []) as ScriptOpenAnswer[];
}

/**
 * Notes an answer that no branch covered. Failing to store it must never
 * interrupt the run that is under way.
 */
export async function noteOpenAnswer(input: {
  userId: string;
  scriptId: string;
  fromSectionId: string;
  answerText: string;
  continuedToSectionId: string | null;
}): Promise<void> {
  const { error } = await db.from('script_open_answers').insert({
    user_id: input.userId,
    script_id: input.scriptId,
    from_section_id: input.fromSectionId,
    answer_text: input.answerText.trim(),
    continued_to_section_id: input.continuedToSectionId
  });

  if (error) console.error('[scriptTree] noting the answer failed:', error);
}
