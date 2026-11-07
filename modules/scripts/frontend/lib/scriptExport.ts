import { sectionName, type Script, type ScriptBranch, type ScriptSection } from '#modules/scripts/frontend/types.ts';
import { branchesFrom, buildTree } from './scriptTree';
import { parseHeadingLine } from './scriptImport';
import { versionSlug } from './version';

/**
 * A script back out again - as text in the import syntax, and as a Word file
 * that looks like the templates it came from.
 *
 * Both are the same walk through the tree, rendered twice. Writing the two
 * separately is how they drift apart, and they must not: importing what was
 * exported has to give the same tree back, or a round through Word silently
 * rearranges the script.
 *
 * One thing the text export cannot carry: a passage's `goal`. The import
 * syntax has no notation for it - `parseRawScript` reads headings, bullets and
 * indentation, nothing else - and inventing one would put the goal into the
 * passage's text on the way back in. The Word export keeps it, as grey italic,
 * exactly where the templates put it.
 */

/* --------------------------------------------------------------- the walk --- */

export type ExportNode =
  /** A numbered passage name at the left margin. */
  | { kind: 'heading'; title: string }
  /** What that passage is for - Word only. */
  | { kind: 'goal'; text: string }
  /** Spoken text. `level` is the answer it hangs under, -1 for a heading. */
  | { kind: 'body'; text: string; level: number }
  /** An answer the other side can give. */
  | { kind: 'answer'; label: string; level: number }
  | { kind: 'blank' };

/** Two spaces for the first answer level, four more per level below - the
 *  indentation `parseRawScript` reads as nesting, and `docxImport` writes. */
function indentFor(level: number): number {
  return level < 0 ? 0 : 2 + 4 * level;
}

/** Where the text under an answer sits: one step further in than the answer. */
function bodyIndent(level: number): number {
  return level < 0 ? 0 : indentFor(level) + 4;
}

export interface Walk {
  nodes: ExportNode[];
  /** True when the script has no structure at all and was written as blocks. */
  plain: boolean;
}

export function walkScript(
  script: Pick<Script, 'root_section_id'> | null,
  sections: ScriptSection[],
  branches: ScriptBranch[]
): Walk {
  const ordered = [...sections].sort((a, b) => a.section_order - b.section_order);

  // A script that was pasted in as prose has no titles and no answers. Giving
  // it invented headings would rename every passage on the way back in, so it
  // goes out the way it came: blocks separated by blank lines.
  const plain =
    branches.length === 0 && ordered.every((section) => !section.title?.trim());

  if (plain) {
    const nodes: ExportNode[] = [];
    for (const section of ordered) {
      const text = (section.section_text ?? '').trim();
      if (!text) continue;
      if (nodes.length > 0) nodes.push({ kind: 'blank' });
      nodes.push({ kind: 'body', text, level: -1 });
    }
    return { nodes, plain };
  }

  const tree = buildTree(script, sections, branches);
  const nodes: ExportNode[] = [];
  const written = new Set<string>();
  let counter = 0;

  /** `1. Script` if the title already says so, otherwise a running number in
   *  front of whatever the passage is called. */
  const headingFor = (section: ScriptSection): string => {
    counter += 1;
    const title = section.title?.trim() ?? '';
    const parsed = parseHeadingLine(title);
    if (parsed) return `${parsed.number}. ${parsed.name}`;
    return `${counter}. ${title || `Abschnitt ${counter}`}`;
  };

  const emitBody = (section: ScriptSection, level: number) => {
    const text = (section.section_text ?? '').trim();
    if (text) nodes.push({ kind: 'body', text, level });
  };

  const emitAnswers = (section: ScriptSection, level: number) => {
    for (const branch of branchesFrom(tree, section.id)) {
      const target = tree.byId.get(branch.to_section_id);
      if (!target) continue;

      nodes.push({ kind: 'blank' });
      nodes.push({ kind: 'answer', label: branch.label, level });

      // Answers converge, and scripts loop back. Writing the passage out a
      // second time would duplicate it on the way in, so the second arrival
      // is a pointer - visible in Word, harmless as a stage direction.
      if (written.has(target.id)) {
        nodes.push({ kind: 'body', text: `# weiter bei „${sectionName(target)}“ #`, level });
        continue;
      }

      written.add(target.id);
      emitBody(target, level);
      emitAnswers(target, level + 1);
    }
  };

  const emitHeading = (section: ScriptSection) => {
    written.add(section.id);
    if (nodes.length > 0) nodes.push({ kind: 'blank' });
    nodes.push({ kind: 'heading', title: headingFor(section) });
    const goal = section.goal?.trim();
    if (goal) nodes.push({ kind: 'goal', text: goal });
    emitBody(section, -1);
    emitAnswers(section, 0);
  };

  const root = tree.rootId ? tree.byId.get(tree.rootId) : undefined;
  if (root) emitHeading(root);

  // Whatever the root cannot reach still belongs to the script. It goes to the
  // end as passages of its own rather than being dropped.
  for (const section of ordered) {
    if (!written.has(section.id)) emitHeading(section);
  }

  return { nodes, plain };
}

/* ------------------------------------------------------------------ text --- */

export function scriptToOutline(
  script: Pick<Script, 'root_section_id'> | null,
  sections: ScriptSection[],
  branches: ScriptBranch[]
): string {
  const { nodes } = walkScript(script, sections, branches);
  const lines: string[] = [];

  const block = (text: string, indent: number) => {
    const prefix = ' '.repeat(indent);
    for (const line of text.split('\n')) {
      lines.push(line.trim() ? prefix + line.trim() : '');
    }
  };

  for (const node of nodes) {
    switch (node.kind) {
      case 'heading':
        lines.push(node.title);
        break;
      case 'goal':
        // No notation for it in the import syntax; see the note at the top.
        break;
      case 'body':
        block(node.text, bodyIndent(node.level));
        break;
      case 'answer':
        lines.push(`${' '.repeat(indentFor(node.level))}- ${node.label}:`);
        break;
      case 'blank':
        if (lines.length > 0) lines.push('');
        break;
    }
  }

  return `${lines.join('\n').trim()}\n`;
}

/* -------------------------------------------------------------- download --- */

/** `Entscheider-Script_v1.2-beta.docx` - the version is part of the name, so
 *  two rounds of the same script do not overwrite each other in Downloads. */
export function exportFileName(
  title: string,
  version: string | null | undefined,
  extension: string
): string {
  const base = (title || 'Skript')
    .trim()
    .replace(/[\\/:*?"<>|]+/g, '-')
    .replace(/\s+/g, '-')
    .replace(/^-+|-+$/g, '');
  const slug = versionSlug(version);
  return `${base || 'Skript'}${slug ? `_v${slug}` : ''}.${extension}`;
}

export function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  // Revoked on the next turn of the loop: Safari has not started reading the
  // object yet when `click()` returns.
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
