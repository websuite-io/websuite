import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { parseScriptJson } from './scriptImport';
import { layoutTree, computeLayout, groupBranches, estimateNodeHeight, estimateLabelWidth, estimateGroupLabelHeight, roundedPath, NODE_WIDTH } from './treeLayout';

interface S {
  id: string;
  section_order: number;
  section_text?: string;
}
interface B {
  from_section_id: string;
  to_section_id: string;
  label?: string;
}

function sections(...ids: string[]): S[] {
  return ids.map((id, i) => ({ id, section_order: i, section_text: `Text von ${id}` }));
}
function edge(from: string, to: string, label = 'Ja', id?: string): B & { id?: string } {
  return { from_section_id: from, to_section_id: to, label, id };
}

/** Two boxes overlap if their rectangles intersect. */
function overlaps(all: S[], positions: Map<string, { x: number; y: number }>): string[] {
  const boxes = all.map((s) => ({
    id: s.id,
    ...positions.get(s.id)!,
    w: NODE_WIDTH,
    h: estimateNodeHeight(s)
  }));
  const hits: string[] = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i];
      const b = boxes[j];
      if (a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h) {
        hits.push(`${a.id}/${b.id}`);
      }
    }
  }
  return hits;
}

describe('layoutTree', () => {
  it('gibt jedem Abschnitt eine Position', () => {
    const all = sections('a', 'b', 'c');
    const positions = layoutTree({ sections: all, branches: [edge('a', 'b')], rootId: 'a' });
    expect([...positions.keys()].sort()).toEqual(['a', 'b', 'c']);
  });

  it('stellt den Einstieg nach oben und jede Antwort darunter', () => {
    const all = sections('hook', 'ja', 'nein', 'ende');
    const branches = [edge('hook', 'ja'), edge('hook', 'nein', 'Nein'), edge('ja', 'ende'), edge('nein', 'ende')];
    const p = layoutTree({ sections: all, branches, rootId: 'hook' });

    for (const id of ['ja', 'nein', 'ende']) expect(p.get(id)!.y).toBeGreaterThan(p.get('hook')!.y);
    expect(p.get('ende')!.y).toBeGreaterThan(p.get('ja')!.y);
    expect(overlaps(all, p)).toEqual([]);
  });

  it('bleibt bei einer Schleife stabil und lässt den Einstieg oben', () => {
    const all = sections('frage', 'kein', 'rueck', 'aus');
    const branches = [
      edge('frage', 'kein'),
      edge('frage', 'rueck'),
      edge('kein', 'rueck', 'Doch'),
      edge('rueck', 'kein', 'Nein'),
      edge('rueck', 'frage', 'Nochmal'),
      edge('kein', 'aus')
    ];
    const p = layoutTree({ sections: all, branches, rootId: 'frage' });

    const top = Math.min(...[...p.values()].map((pos) => pos.y));
    expect(p.get('frage')!.y).toBe(top);
    expect(overlaps(all, p)).toEqual([]);
  });

  it('legt nicht erreichbare Abschnitte überlappungsfrei dazu', () => {
    const all = sections('a', 'b', 'lose1', 'lose2');
    const p = layoutTree({ sections: all, branches: [edge('a', 'b'), edge('lose1', 'lose2')], rootId: 'a' });
    expect(p.size).toBe(4);
    expect(overlaps(all, p)).toEqual([]);
  });

  it('ordnet das Entscheider-Skript ohne Überlappung', () => {
    const raw = readFileSync('modules/scripts/frontend/test/fixtures/talk-tree.json', 'utf8');
    const parsed = parseScriptJson(raw)!;
    const all: S[] = parsed.sections.map((s, i) => ({ id: s.key, section_order: i, section_text: s.text }));
    const branches = parsed.branches.map((b) => edge(b.from, b.to, b.label));
    const p = layoutTree({ sections: all, branches, rootId: all[0].id });

    expect(p.size).toBe(all.length);
    expect(overlaps(all, p)).toEqual([]);
    expect(p.get(all[0].id)!.y).toBe(Math.min(...[...p.values()].map((pos) => pos.y)));
  });
});

describe('computeLayout', () => {
  it('gibt jeder Antwort einen Platz, der weder Antworten noch Kästen überdeckt', () => {
    const raw = readFileSync('modules/scripts/frontend/test/fixtures/talk-tree.json', 'utf8');
    const parsed = parseScriptJson(raw)!;
    const all: S[] = parsed.sections.map((s, i) => ({ id: s.key, section_order: i, section_text: s.text }));
    const branches = parsed.branches.map((b, i) => edge(b.from, b.to, b.label, `b${i}`));
    const layout = computeLayout({ sections: all, branches, rootId: all[0].id });

    type R = { x: number; y: number; w: number; h: number };
    const hit = (a: R, b: R) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
    const boxes: R[] = all.map((s) => ({ ...layout.nodes.get(s.id)!, w: NODE_WIDTH, h: estimateNodeHeight(s) }));
    const groups = groupBranches(branches, new Set(all.map((s) => s.id)));
    const labels: R[] = groups.flatMap((g) => {
      const route = layout.edges.get(g.id);
      if (!route) return [];
      const w = Math.max(...g.labels.map((l) => estimateLabelWidth(l)));
      const h = estimateGroupLabelHeight(g.labels.length);
      return [{ x: route.label.x - w / 2, y: route.label.y - h / 2, w, h }];
    });

    expect(labels.length).toBe(groups.length);
    for (let i = 0; i < labels.length; i++) {
      for (let j = i + 1; j < labels.length; j++) expect(hit(labels[i], labels[j])).toBe(false);
      for (const box of boxes) expect(hit(labels[i], box)).toBe(false);
    }
  });
});

describe('groupBranches', () => {
  it('fasst Antworten zwischen denselben zwei Abschnitten zu einer Linie zusammen', () => {
    const known = new Set(['a', 'b', 'c']);
    const groups = groupBranches(
      [edge('a', 'b', 'Agentur', 'x1'), edge('a', 'c', 'Nein', 'x2'), edge('a', 'b', 'inhouse', 'x3'), edge('b', 'a', 'Zurück', 'x4')],
      known
    );
    expect(groups.map((g) => g.id)).toEqual(['x1', 'x2', 'x4']);
    expect(groups[0].branchIds).toEqual(['x1', 'x3']);
    expect(groups[0].labels).toEqual(['Agentur', 'inhouse']);
  });

  it('gibt dem Layout nur eine Linie je Paar und lässt Platz für alle Antworten', () => {
    const all = sections('a', 'b');
    const layout = computeLayout({
      sections: all,
      branches: [edge('a', 'b', 'Agentur', 'x1'), edge('a', 'b', 'inhouse', 'x2'), edge('a', 'b', 'läuft gut', 'x3')],
      rootId: 'a'
    });
    expect([...layout.edges.keys()]).toEqual(['x1']);
    const gap = layout.nodes.get('b')!.y - (layout.nodes.get('a')!.y + estimateNodeHeight(all[0]));
    expect(gap).toBeGreaterThanOrEqual(estimateGroupLabelHeight(3));
  });
});

describe('roundedPath', () => {
  it('beginnt und endet an den Punkten und rundet die Knicke', () => {
    const d = roundedPath([{ x: 0, y: 0 }, { x: 0, y: 50 }, { x: 80, y: 50 }]);
    expect(d.startsWith('M0,0')).toBe(true);
    expect(d.endsWith('L80,50')).toBe(true);
    expect(d).toContain('Q0,50');
  });
});
