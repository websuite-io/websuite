import dagre from '@dagrejs/dagre';
import type { ScriptSection, ScriptBranch } from '#modules/scripts/frontend/types.ts';

/**
 * Places the passages of a script on the canvas in layers.
 *
 * A conversation script is a directed graph, not a tree: several answers from
 * different passages regularly lead into the same one ("Doch Bedarf" and "Ja"
 * both arrive at the identity passage). Placing such a graph by hand means
 * dragging every box, so this derives a readable arrangement instead - one row
 * per conversation step, children under the passages they follow.
 *
 * The arranging itself is dagre's layered (Sugiyama) layout: it minimises
 * crossings, routes long edges around the rows in between instead of through
 * them, and keeps room for each answer label. The home-grown version before it
 * used fixed 280 x 170 cells, knew neither box heights nor labels, and its
 * final centring step undid its own ordering - "Anordnen" piled boxes and
 * labels on top of each other.
 */

/** Width of a passage box - `ScriptTreeSectionNode.svelte` draws it this wide. */
export const NODE_WIDTH = 260;

/** Space between boxes in a row, and between rows (dagre halves it around labels). */
const NODE_GAP = 56;
const RANK_GAP = 96;

const LABEL_HEIGHT = 28;
const LABEL_MAX_WIDTH = 190;

export interface LayoutPosition {
  x: number;
  y: number;
}

type LayoutSection = Pick<ScriptSection, 'id' | 'section_order'> &
  Partial<Pick<ScriptSection, 'section_text' | 'links_to_script_id'>>;
type LayoutBranch = Pick<ScriptBranch, 'from_section_id' | 'to_section_id'> &
  Partial<Pick<ScriptBranch, 'label' | 'id'>>;

/** Wie das Layout eine Antwort führt: die Linie und der freie Platz für ihr Etikett. */
export interface EdgeRoute {
  points: LayoutPosition[];
  label: LayoutPosition;
}

export interface TreeLayout {
  /** Obere linke Ecke je Abschnitt. */
  nodes: Map<string, LayoutPosition>;
  /** Je Antwort (nach `id`), Rückkanten eingeschlossen. */
  edges: Map<string, EdgeRoute>;
}

/**
 * How tall a box will be. The canvas measures the real height only after
 * drawing, and the layout is needed before - so it is estimated from what the
 * box shows: a title, up to three lines of text, maybe a row of badges.
 */
export function estimateNodeHeight(section: LayoutSection): number {
  const text = (section.section_text ?? '').trim();
  const lines = section.links_to_script_id ? 1 : Math.min(3, Math.max(1, Math.ceil(text.length / 38)));
  return 30 + 20 + lines * 18 + 26;
}

/** How wide an answer label will be - roughly 7px per character, capped like the chip. */
export function estimateLabelWidth(label: string | undefined): number {
  const text = (label ?? '').trim();
  return Math.min(LABEL_MAX_WIDTH, Math.max(48, text.length * 7 + 36));
}

/** Höhe einer Antwortzeile im Etikett und wie viele davon sichtbar bleiben. */
export const ANSWER_ROW_HEIGHT = 26;
export const ANSWER_ROWS_VISIBLE = 4;

/** Wie hoch das Etikett einer Linie mit `count` Antworten wird (mit „+n weitere"). */
export function estimateGroupLabelHeight(count: number): number {
  const rows = Math.min(count, ANSWER_ROWS_VISIBLE) + (count > ANSWER_ROWS_VISIBLE ? 1 : 0);
  return Math.max(LABEL_HEIGHT, rows * ANSWER_ROW_HEIGHT + 6);
}

/** Alle Antworten von einem Abschnitt zu einem anderen - eine Linie im Bild. */
export interface BranchGroup {
  /** Schlüssel der Linie: die Kennung der ersten Antwort der Gruppe. */
  id: string;
  from: string;
  to: string;
  /** Die Kennungen der Antworten, in der Reihenfolge der Eingabe. */
  branchIds: string[];
  labels: string[];
}

/**
 * Fasst Antworten zwischen denselben zwei Kästen zusammen. Editor und Layout
 * rufen dieselbe Funktion auf, damit der Schlüssel einer Linie bei beiden gleich
 * ist.
 */
export function groupBranches(
  branches: LayoutBranch[],
  known: Set<string>
): BranchGroup[] {
  const groups = new Map<string, BranchGroup>();
  branches.forEach((branch, index) => {
    const from = branch.from_section_id;
    const to = branch.to_section_id;
    if (!known.has(from) || !known.has(to) || from === to) return;
    const key = `${from}>${to}`;
    const id = branch.id ?? `e${index}`;
    const group = groups.get(key);
    if (group) {
      group.branchIds.push(id);
      group.labels.push(branch.label ?? '');
    } else {
      groups.set(key, { id, from, to, branchIds: [id], labels: [branch.label ?? ''] });
    }
  });
  return [...groups.values()];
}

/**
 * Edges that point back to a passage already on the way from the root.
 *
 * A script may loop - "Doch, schon" back to the question before. Left in, such
 * an edge lets the layout turn the graph around and push the entry point
 * down. Found by a walk from the root, so "back" means back in the
 * conversation, not just in the list. They go into the layout reversed, so
 * they get a place for their answer without pulling on the arrangement.
 */
function backEdges(
  rootId: string | null,
  ids: string[],
  outgoing: Map<string, string[]>
): Set<string> {
  const back = new Set<string>();
  const state = new Map<string, 'open' | 'done'>();

  const visit = (id: string) => {
    state.set(id, 'open');
    for (const next of outgoing.get(id) ?? []) {
      const seen = state.get(next);
      if (seen === 'open') back.add(`${id}>${next}`);
      else if (!seen) visit(next);
    }
    state.set(id, 'done');
  };

  if (rootId) visit(rootId);
  for (const id of ids) if (!state.has(id)) visit(id);
  return back;
}

/** Nur die Positionen - so brauchen es Import und Fassungen. */
export function layoutTree(input: {
  sections: LayoutSection[];
  branches: LayoutBranch[];
  rootId: string | null;
}): Map<string, LayoutPosition> {
  return computeLayout(input).nodes;
}

/**
 * Positionen und Linienführung.
 *
 * dagre plant für jede Antwort einen eigenen Platz zwischen den Zeilen und
 * eine Linie dorthin. Zeichnet der Editor die Linie selbst von Griff zu Griff
 * und setzt die Antwort in ihre Mitte, landen Antworten aufeinander und auf
 * Kästen - deshalb gibt es die Führung hier mit heraus.
 */
export function computeLayout(input: {
  sections: LayoutSection[];
  branches: LayoutBranch[];
  rootId: string | null;
}): TreeLayout {
  const ordered = [...input.sections].sort((a, b) => a.section_order - b.section_order);
  const ids = ordered.map((s) => s.id);
  const known = new Set(ids);
  const rootId = input.rootId && known.has(input.rootId) ? input.rootId : (ids[0] ?? null);

  const outgoing = new Map<string, string[]>();
  for (const branch of input.branches) {
    if (!known.has(branch.from_section_id) || !known.has(branch.to_section_id)) continue;
    if (branch.from_section_id === branch.to_section_id) continue;
    outgoing.set(branch.from_section_id, [
      ...(outgoing.get(branch.from_section_id) ?? []),
      branch.to_section_id
    ]);
  }
  const back = backEdges(rootId, ids, outgoing);

  const graph = new dagre.graphlib.Graph({ multigraph: true });
  graph.setGraph({
    rankdir: 'TB',
    nodesep: NODE_GAP,
    ranksep: RANK_GAP,
    edgesep: 24,
    marginx: 0,
    marginy: 0,
    ranker: 'network-simplex'
  });
  graph.setDefaultEdgeLabel(() => ({}));

  // The root first, then the script's own order - dagre keeps insertion order
  // as its starting point, so the author's order survives where nothing else
  // decides.
  const heights = new Map<string, number>();
  for (const section of [...ordered].sort((a, b) => (a.id === rootId ? -1 : b.id === rootId ? 1 : 0))) {
    const height = estimateNodeHeight(section);
    heights.set(section.id, height);
    graph.setNode(section.id, { width: NODE_WIDTH, height });
  }

  // Mehrere Antworten zwischen denselben zwei Kästen sind eine Linie mit einem
  // Etikett, das alle Antworten untereinander trägt - nicht je Antwort eine Linie.
  for (const group of groupBranches(input.branches, known)) {
    const { from, to } = group;
    // Eine Rückkante geht umgedreht ins Layout: so zieht sie den Einstieg nicht
    // nach unten, bekommt aber trotzdem einen freien Platz für ihre Antworten.
    const reversed = back.has(`${from}>${to}`);
    graph.setEdge(
      reversed ? to : from,
      reversed ? from : to,
      {
        width: Math.max(...group.labels.map((label) => estimateLabelWidth(label))),
        height: estimateGroupLabelHeight(group.labels.length),
        labelpos: 'c',
        reversed
      },
      group.id
    );
  }

  dagre.layout(graph);

  // dagre answers with centres; the canvas wants the top-left corner.
  const positions = new Map<string, LayoutPosition>();
  for (const id of ids) {
    const node = graph.node(id);
    if (!node) continue;
    positions.set(id, {
      x: Math.round(node.x - NODE_WIDTH / 2),
      y: Math.round(node.y - (heights.get(id) ?? 0) / 2)
    });
  }

  const edges = new Map<string, EdgeRoute>();
  for (const e of graph.edges()) {
    const route = graph.edge(e) as {
      points?: LayoutPosition[];
      x?: number;
      y?: number;
      reversed?: boolean;
    };
    if (!e.name || !route?.points || route.x === undefined || route.y === undefined) continue;
    const points = route.points.map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) }));
    edges.set(e.name, {
      points: route.reversed ? points.reverse() : points,
      label: { x: Math.round(route.x), y: Math.round(route.y) }
    });
  }

  return { nodes: positions, edges };
}

/**
 * Eine Linie durch die Punkte des Layouts, an den Knicken gerundet.
 *
 * Gerade Stücke mit runden Ecken statt einer Kurve durch alle Punkte: so
 * bleibt die Linie dort, wo dagre Platz gelassen hat, und läuft nicht in
 * einem Bogen über den Nachbarkasten.
 */
export function roundedPath(points: LayoutPosition[], radius = 10): string {
  if (points.length === 0) return '';
  if (points.length < 3) return points.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' ');

  let d = `M${points[0].x},${points[0].y}`;
  for (let i = 1; i < points.length - 1; i++) {
    const prev = points[i - 1];
    const at = points[i];
    const next = points[i + 1];
    const inLen = Math.hypot(at.x - prev.x, at.y - prev.y);
    const outLen = Math.hypot(next.x - at.x, next.y - at.y);
    const r = Math.min(radius, inLen / 2, outLen / 2);
    if (r < 1) {
      d += ` L${at.x},${at.y}`;
      continue;
    }
    const before = { x: at.x - ((at.x - prev.x) / inLen) * r, y: at.y - ((at.y - prev.y) / inLen) * r };
    const after = { x: at.x + ((next.x - at.x) / outLen) * r, y: at.y + ((next.y - at.y) / outLen) * r };
    d += ` L${before.x},${before.y} Q${at.x},${at.y} ${after.x},${after.y}`;
  }
  const last = points[points.length - 1];
  return `${d} L${last.x},${last.y}`;
}
