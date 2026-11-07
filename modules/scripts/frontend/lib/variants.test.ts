import { describe, it, expect } from 'vitest';
import { buildTree } from './scriptTree';
import { readFileSync } from 'node:fs';
import { parseScriptJson } from './scriptImport';
import {
  answerCoverage,
  countVariants,
  coveringVariants,
  formatVariantCount,
  isSilent,
  nextVariant,
  variantStats
} from './variants';
import type { ScriptBranch, ScriptSection } from '#modules/scripts/frontend/types.ts';

function section(id: string, order: number, extra: Partial<ScriptSection> = {}): ScriptSection {
  return {
    id,
    script_id: 'x',
    section_text: id,
    section_order: order,
    created_at: '',
    ...extra
  } as ScriptSection;
}

function branch(id: string, from: string, to: string, label: string, position = 0): ScriptBranch {
  return {
    id,
    script_id: 'x',
    from_section_id: from,
    to_section_id: to,
    label,
    position
  } as ScriptBranch;
}

describe('coveringVariants', () => {
  it('liefert für ein Skript ohne Zweige genau eine Variante in der Reihenfolge', () => {
    const tree = buildTree(null, [section('b', 2), section('a', 1)], []);
    const variants = coveringVariants(tree);

    expect(variants).toHaveLength(1);
    expect(variants[0].steps.map((s) => s.section.id)).toEqual(['a', 'b']);
    expect(variants[0].choices).toEqual([]);
  });

  // hook -Ja-> pitch -Ja-> termin
  //      \-Nein-> skala  \-Nein-> ende
  const sections = ['hook', 'pitch', 'skala', 'termin', 'ende'].map((id, i) => section(id, i));
  const branches = [
    branch('b1', 'hook', 'pitch', 'Ja', 0),
    branch('b2', 'hook', 'skala', 'Nein', 1),
    branch('b3', 'pitch', 'termin', 'Ja', 0),
    branch('b4', 'pitch', 'ende', 'Nein', 1)
  ];
  const tree = buildTree(null, sections, branches);

  it('beginnt mit dem Weg über die jeweils erste Antwort', () => {
    const variants = coveringVariants(tree);
    expect(variants[0].key).toBe('hook>b1>b3');
    expect(variants[0].choices).toEqual(['Ja', 'Ja']);
  });

  it('deckt jede Antwort ab, ohne jede Kombination aufzuzählen', () => {
    const variants = coveringVariants(tree);
    const used = new Set(variants.flatMap((v) => v.steps.map((s) => s.branchId)));
    for (const id of ['b1', 'b2', 'b3', 'b4']) expect(used.has(id)).toBe(true);
    expect(variants.map((v) => v.choices)).toEqual([['Ja', 'Ja'], ['Nein'], ['Ja', 'Nein']]);
  });

  it('bleibt klein, wenn sich Gabeln multiplizieren', () => {
    // Zehn Gabeln mit je zwei Antworten hintereinander: 1024 Wege, aber zwei
    // Varianten reichen, um jede Antwort einmal zu sagen.
    const chain = Array.from({ length: 11 }, (_, i) => section(`n${i}`, i));
    const forks = Array.from({ length: 10 }, (_, i) => [
      branch(`a${i}`, `n${i}`, `n${i + 1}`, 'Ja', 0),
      branch(`z${i}`, `n${i}`, `n${i + 1}`, 'Nein', 1)
    ]).flat();
    const variants = coveringVariants(buildTree(null, chain, forks));
    expect(variants.length).toBeLessThanOrEqual(11);
    const used = new Set(variants.flatMap((v) => v.steps.flatMap((s) => s.branchId ?? [])));
    expect(used.size).toBe(20);
  });

  it('spricht eine einzelne Antwort mit, zählt sie aber nicht als Wahl', () => {
    const variants = coveringVariants(
      buildTree(null, [section('hook', 0), section('bedarf', 1)], [
        branch('b1', 'hook', 'bedarf', 'Worum geht’s?')
      ])
    );
    expect(variants[0].steps[1].answer).toBe('Worum geht’s?');
    expect(variants[0].choices).toEqual([]);
  });

  it('läuft nicht im Kreis und deckt auch die Antwort ab, die zurückführt', () => {
    // frage -Ja-> ende; frage -Kein Interesse-> kein -Doch-> rueck -> ende
    //                                         \-Wirklich nicht-> aus
    // Die Antwort „Doch" führt zur Rückfrage, die auch direkt von „frage" erreichbar ist.
    const s = ['frage', 'ende', 'kein', 'aus', 'rueck'].map((id, i) => section(id, i));
    const b = [
      branch('b1', 'frage', 'ende', 'Ja', 0),
      branch('b2', 'frage', 'kein', 'Kein Interesse', 1),
      branch('b5', 'frage', 'rueck', 'Worum geht es?', 2),
      branch('b3', 'kein', 'rueck', 'Doch', 0),
      branch('b4', 'kein', 'aus', 'Wirklich nicht', 1),
      branch('b6', 'rueck', 'ende', 'Ok', 0),
      branch('b7', 'rueck', 'kein', 'Nein', 1)
    ];
    const variants = coveringVariants(buildTree(null, s, b));
    for (const variant of variants) {
      const ids = variant.steps.map((step) => step.section.id);
      expect(new Set(ids).size).toBe(ids.length);
    }
    const used = new Set(variants.flatMap((v) => v.steps.map((x) => x.branchId)));
    for (const id of ['b1', 'b2', 'b3', 'b4', 'b5', 'b6', 'b7']) expect(used.has(id)).toBe(true);
  });

  it('endet an einer Übergabe in ein anderes Skript', () => {
    const s = [section('a', 0), section('weiter', 1, { links_to_script_id: 'y' }), section('c', 2)];
    const b = [branch('b1', 'a', 'weiter', 'Erfolg'), branch('b2', 'weiter', 'c', 'x')];
    const variants = coveringVariants(buildTree(null, s, b));
    expect(variants).toHaveLength(1);
    expect(variants[0].steps.map((x) => x.section.id)).toEqual(['a', 'weiter']);
  });
});

describe('nextVariant', () => {
  const sections = ['a', 'b', 'c', 'd'].map((id, i) => section(id, i));
  const branches = [
    branch('b1', 'a', 'b', 'x', 0),
    branch('b2', 'a', 'c', 'y', 1),
    branch('b3', 'a', 'd', 'z', 2)
  ];
  const tree = buildTree(null, sections, branches);
  const variants = coveringVariants(tree);

  it('nimmt die Variante mit noch nie geübten Antworten', () => {
    const stats = variantStats([{ variant: 'a>b1', completed_at: '2026-10-01' }]);
    expect(nextVariant(variants, stats)?.key).toBe('a>b2');
    expect(answerCoverage(tree, stats)).toEqual({ practiced: 1, total: 3 });
  });

  it('nimmt, wenn alles geübt ist, die am längsten nicht geübte', () => {
    const stats = variantStats([
      { variant: 'a>b1', completed_at: '2026-10-03' },
      { variant: 'a>b2', completed_at: '2026-10-01' },
      { variant: 'a>b3', completed_at: '2026-10-02' }
    ]);
    expect(nextVariant(variants, stats)?.key).toBe('a>b2');
  });

  it('gibt nicht zweimal hintereinander dieselbe aus', () => {
    const stats = variantStats([
      { variant: 'a>b1', completed_at: '2026-10-01' },
      { variant: 'a>b2', completed_at: '2026-10-02' },
      { variant: 'a>b3', completed_at: '2026-10-03' }
    ]);
    expect(nextVariant(variants, stats, 'a>b1')?.key).toBe('a>b2');
  });
});

describe('isSilent', () => {
  it('erkennt „weiter" und leere Kanten', () => {
    expect(isSilent('weiter')).toBe(true);
    expect(isSilent(' ')).toBe(true);
    expect(isSilent('Ja')).toBe(false);
  });
});

describe('countVariants', () => {
  it('zählt ein Skript ohne Gabel als eine Variante', () => {
    const tree = buildTree(null, [section('a', 0), section('b', 1), section('c', 2)], []);
    expect(countVariants(tree)).toEqual({ count: 1, capped: false });
  });

  it('multipliziert Gabeln hintereinander', () => {
    const s = ['a', 'b', 'c'].map((id, i) => section(id, i));
    const b = [
      branch('b1', 'a', 'b', 'Ja', 0),
      branch('b2', 'a', 'b', 'Nein', 1),
      branch('b3', 'b', 'c', 'Ja', 0),
      branch('b4', 'b', 'c', 'Nein', 1)
    ];
    expect(countVariants(buildTree(null, s, b)).count).toBe(4);
  });

  it('zählt parallele Antworten zwischen denselben Abschnitten einzeln', () => {
    const s = [section('a', 0), section('b', 1)];
    const b = [
      branch('b1', 'a', 'b', 'Nein', 0),
      branch('b2', 'a', 'b', 'Agentur', 1),
      branch('b3', 'a', 'b', 'Inhouse', 2)
    ];
    expect(countVariants(buildTree(null, s, b)).count).toBe(3);
  });

  it('wiederholt keine Schleife und zählt keine Sackgasse', () => {
    // frage -> ende | frage -> kein -> frage (zurück, Sackgasse) | kein -> aus
    const s = ['frage', 'ende', 'kein', 'aus'].map((id, i) => section(id, i));
    const b = [
      branch('b1', 'frage', 'ende', 'Ja', 0),
      branch('b2', 'frage', 'kein', 'Nein', 1),
      branch('b3', 'kein', 'frage', 'Doch', 0),
      branch('b4', 'kein', 'aus', 'Wirklich nicht', 1)
    ];
    expect(countVariants(buildTree(null, s, b)).count).toBe(2);
  });

  it('endet an einer Übergabe', () => {
    const s = [section('a', 0), section('weiter', 1, { links_to_script_id: 'y' }), section('c', 2)];
    const b = [branch('b1', 'a', 'weiter', 'Erfolg'), branch('b2', 'weiter', 'c', 'x')];
    expect(countVariants(buildTree(null, s, b)).count).toBe(1);
  });

  it('hält sich an die Grenze und sagt es', () => {
    const s = ['a', 'b', 'c'].map((id, i) => section(id, i));
    const b = [
      branch('b1', 'a', 'b', 'Ja', 0),
      branch('b2', 'a', 'b', 'Nein', 1),
      branch('b3', 'b', 'c', 'Ja', 0),
      branch('b4', 'b', 'c', 'Nein', 1)
    ];
    const result = countVariants(buildTree(null, s, b), 3);
    expect(result).toEqual({ count: 3, capped: true });
    expect(formatVariantCount(result)).toBe('über 3');
    expect(formatVariantCount({ count: 1234, capped: false })).toBe('1.234');
  });

  it('stimmt beim verzweigten Telefonskript mit einer ausgeschriebenen Aufzählung überein', () => {
    const parsed = parseScriptJson(
      readFileSync('modules/scripts/frontend/test/fixtures/talk-tree.json', 'utf8')
    )!;
    const s = parsed.sections.map((x, i) => section(x.key, i));
    const b = parsed.branches.map((x, i) => branch(`b${i}`, x.from, x.to, x.label, i));
    const tree = buildTree(null, s, b);

    // Unabhängig nachgezählt: jeden Weg als Liste ausschreiben.
    const out = new Map<string, string[]>();
    for (const x of b) out.set(x.from_section_id, [...(out.get(x.from_section_id) ?? []), x.to_section_id]);
    const paths: string[][] = [];
    const go = (path: string[]) => {
      const nexts = out.get(path[path.length - 1]) ?? [];
      if (nexts.length === 0) return void paths.push(path);
      for (const n of nexts) if (!path.includes(n)) go([...path, n]);
    };
    go([s[0].id]);

    const result = countVariants(tree);
    expect(result.capped).toBe(false);
    expect(result.count).toBe(paths.length);
    expect(result.count).toBeGreaterThan(500);
  });
});
