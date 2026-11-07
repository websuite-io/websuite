import { db } from '#core/api/db.ts';
import type { Script, ScriptBranch, ScriptSection, ScriptSnapshot, ScriptVersion, SnapshotBranch, SnapshotSection } from '#modules/scripts/frontend/types.ts';
import type { ImportedScript } from './scriptImport';
import { sanitizeText } from './errorDetection';
import { layoutTree } from './treeLayout';
import { compareVersions } from './version';

/**
 * Versions of a script, and what happens to the learning progress when one
 * replaces another.
 *
 * These scripts live in Word. A round of calls shows that an objection is
 * missing, the wording changes, the file is imported again - and the previous
 * round has to stay readable, because the old wording is sometimes the better
 * one. So every import keeps its .docx and a snapshot of the tree it produced.
 *
 * The hard part is not the filing, it is the progress. A passage that did not
 * change must keep its row id, or a week of practice is silently thrown away
 * every time a single sentence elsewhere is edited. A passage that *did*
 * change must lose it, because a score for wording that no longer exists is
 * worse than no score at all. That is the whole rule, and `diffSnapshots`
 * exists to show it before it is applied.
 */

export const SCRIPT_FILE_BUCKET = 'script-files';

/* --------------------------------------------------------------- snapshots --- */

/** Whitespace is not a change: Word re-flows paragraphs on its own. */
function normalize(text: string): string {
  return sanitizeText(text ?? '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function snapshotFromRows(
  sections: ScriptSection[],
  branches: ScriptBranch[],
  description?: string | null
): ScriptSnapshot {
  const ordered = [...sections].sort((a, b) => a.section_order - b.section_order);
  const known = new Set(ordered.map((section) => section.id));

  return {
    sections: ordered.map((section) => ({
      key: section.id,
      title: section.title?.trim() ?? '',
      text: section.section_text ?? '',
      goal: section.goal?.trim() || undefined,
      outcome: section.outcome || undefined
    })),
    branches: [...branches]
      .filter((branch) => known.has(branch.from_section_id) && known.has(branch.to_section_id))
      .sort((a, b) => a.position - b.position)
      .map((branch) => ({
        from: branch.from_section_id,
        to: branch.to_section_id,
        label: branch.label,
        outcome: branch.outcome || undefined
      })),
    description: description?.trim() || undefined
  };
}

/** What a fresh import produced, in the same shape - so the first version of a
 *  script and every later one are stored identically. */
export function snapshotFromImport(
  parsed: ImportedScript,
  goals: Record<string, string>,
  description?: string | null
): ScriptSnapshot {
  return {
    sections: parsed.sections.map((section) => ({
      key: section.key,
      title: section.title,
      text: section.text,
      goal: section.goal ?? goals[section.title] ?? undefined,
      outcome: section.outcome
    })),
    branches: parsed.branches.map((branch) => ({ ...branch })),
    description: description?.trim() || undefined
  };
}

/* ------------------------------------------------------------------ paths --- */

/**
 * Every passage named by the way you get to it - `1. Script › Entscheider gibt
 * E-Mail-Adresse`.
 *
 * This is what makes two imports comparable at all. The keys are row ids on
 * one side and throwaway handles on the other, and the titles of answer
 * passages repeat: "Kein Interesse" hangs under three different questions. The
 * route to a passage is the one thing that stays the same across a re-import.
 */
export function pathKeys(snapshot: ScriptSnapshot): Map<string, string> {
  const incoming = new Map<string, SnapshotBranch[]>();
  for (const branch of snapshot.branches) {
    incoming.set(branch.to, [...(incoming.get(branch.to) ?? []), branch]);
  }

  const paths = new Map<string, string>();
  const roots = snapshot.sections.filter((section) => !incoming.has(section.key));

  const outgoing = new Map<string, SnapshotBranch[]>();
  for (const branch of snapshot.branches) {
    outgoing.set(branch.from, [...(outgoing.get(branch.from) ?? []), branch]);
  }

  const visit = (key: string, path: string) => {
    if (paths.has(key)) return;
    paths.set(key, path);
    for (const branch of outgoing.get(key) ?? []) {
      visit(branch.to, `${path} › ${branch.label}`);
    }
  };

  for (const [index, root] of roots.entries()) {
    visit(root.key, root.title || `Abschnitt ${index + 1}`);
  }
  // A passage only reachable through a cycle has no route from a root; it
  // still needs a name, so it becomes one.
  for (const section of snapshot.sections) {
    if (!paths.has(section.key)) visit(section.key, section.title || section.key);
  }

  return paths;
}

/* ------------------------------------------------------------------- diff --- */

export type SectionStatus = 'new' | 'changed' | 'unchanged' | 'removed';

export interface SectionDiff {
  status: SectionStatus;
  /** What to call it in the preview. */
  name: string;
  /** The incoming passage's handle, absent for one that falls away. */
  key?: string;
  /** The row this passage continues, absent for a new one. */
  sectionId?: string;
}

export interface AnswerDiff {
  status: 'new' | 'removed';
  label: string;
  /** The passage the answer hangs under. */
  from: string;
}

export interface VersionDiff {
  sections: SectionDiff[];
  answers: AnswerDiff[];
  /** Ids to keep, by the incoming passage's handle. */
  keep: Map<string, string>;
}

/** Titles that occur exactly once can be matched on their own. */
function uniqueTitles(sections: SnapshotSection[]): Map<string, string> {
  const counts = new Map<string, number>();
  for (const section of sections) {
    const title = section.title.trim();
    if (title) counts.set(title, (counts.get(title) ?? 0) + 1);
  }
  const out = new Map<string, string>();
  for (const section of sections) {
    const title = section.title.trim();
    if (title && counts.get(title) === 1) out.set(title, section.key);
  }
  return out;
}

/**
 * What the new file does to the current script.
 *
 * The passage is looked up by title first and by route second. Title first is
 * the forgiving order: rename an answer and everything below it keeps its
 * route-name but not its title - rename nothing and edit a heading's wording,
 * and the route is what still matches.
 */
export function diffSnapshots(current: ScriptSnapshot, incoming: ScriptSnapshot): VersionDiff {
  const currentPaths = pathKeys(current);
  const incomingPaths = pathKeys(incoming);

  const currentByTitle = uniqueTitles(current.sections);
  const currentByPath = new Map<string, string>();
  for (const [key, path] of currentPaths) currentByPath.set(path, key);

  const currentByKey = new Map(current.sections.map((section) => [section.key, section]));

  const matched = new Map<string, string>(); // incoming key -> current key
  const taken = new Set<string>();

  const claim = (incomingKey: string, currentKey: string | undefined) => {
    if (!currentKey || taken.has(currentKey)) return false;
    matched.set(incomingKey, currentKey);
    taken.add(currentKey);
    return true;
  };

  const incomingByTitle = uniqueTitles(incoming.sections);
  for (const section of incoming.sections) {
    const title = section.title.trim();
    if (title && incomingByTitle.get(title) === section.key) {
      claim(section.key, currentByTitle.get(title));
    }
  }
  for (const section of incoming.sections) {
    if (matched.has(section.key)) continue;
    claim(section.key, currentByPath.get(incomingPaths.get(section.key) ?? ''));
  }

  const sections: SectionDiff[] = [];
  const keep = new Map<string, string>();

  for (const section of incoming.sections) {
    const name = incomingPaths.get(section.key) ?? section.title;
    const currentKey = matched.get(section.key);
    if (!currentKey) {
      sections.push({ status: 'new', name, key: section.key });
      continue;
    }
    const before = currentByKey.get(currentKey)!;
    if (normalize(before.text) === normalize(section.text)) {
      keep.set(section.key, currentKey);
      sections.push({ status: 'unchanged', name, key: section.key, sectionId: currentKey });
    } else {
      sections.push({ status: 'changed', name, key: section.key, sectionId: currentKey });
    }
  }

  for (const section of current.sections) {
    if (taken.has(section.key)) continue;
    sections.push({
      status: 'removed',
      name: currentPaths.get(section.key) ?? section.title,
      sectionId: section.key
    });
  }

  // An answer is an edge, so it is compared as the pair of where it starts and
  // what it is called - not by an id, which a re-import never carries over.
  const edgeName = (paths: Map<string, string>, branch: SnapshotBranch) =>
    `${paths.get(branch.from) ?? branch.from} › ${branch.label}`;

  const before = new Map(current.branches.map((b) => [edgeName(currentPaths, b), b]));
  const after = new Map(incoming.branches.map((b) => [edgeName(incomingPaths, b), b]));

  const answers: AnswerDiff[] = [];
  for (const [name, branch] of after) {
    if (!before.has(name)) {
      answers.push({ status: 'new', label: branch.label, from: incomingPaths.get(branch.from) ?? '' });
    }
  }
  for (const [name, branch] of before) {
    if (!after.has(name)) {
      answers.push({ status: 'removed', label: branch.label, from: currentPaths.get(branch.from) ?? '' });
    }
  }

  return { sections, answers, keep };
}

export function diffCounts(diff: VersionDiff) {
  const count = (status: SectionStatus) =>
    diff.sections.filter((section) => section.status === status).length;
  return {
    new: count('new'),
    changed: count('changed'),
    unchanged: count('unchanged'),
    removed: count('removed'),
    answersNew: diff.answers.filter((answer) => answer.status === 'new').length,
    answersRemoved: diff.answers.filter((answer) => answer.status === 'removed').length
  };
}

/* ------------------------------------------------------------------ files --- */

/** `<scriptId>/<versionId>.docx` - one path per version, so nothing collides
 *  and a version's file is findable from its row alone. */
export function scriptFilePath(scriptId: string, versionId: string, fileName: string): string {
  const extension = /\.([a-z0-9]+)$/i.exec(fileName)?.[1]?.toLowerCase() ?? 'docx';
  return `${scriptId}/${versionId}.${extension}`;
}

export async function uploadScriptFile(
  path: string,
  file: Blob,
  contentType?: string
): Promise<string | null> {
  const { error } = await db.storage
    .from(SCRIPT_FILE_BUCKET)
    .upload(path, file, { contentType: contentType ?? file.type, upsert: true });

  if (error) {
    console.error('[scriptVersions] storing the Word file failed:', error);
    return null;
  }
  return path;
}

export async function scriptFileUrl(path: string): Promise<string | null> {
  const { data } = await db.storage
    .from(SCRIPT_FILE_BUCKET)
    .createSignedUrl(path, 60 * 60);
  return data?.signedUrl ?? null;
}

/* ------------------------------------------------------------------- rows --- */

/** Newest version first, by version number rather than by date: a `1.3`
 *  imported after a `2.0-alpha` is still the older round. */
export async function loadVersions(scriptId: string): Promise<ScriptVersion[]> {
  const { data, error } = await db
    .from('script_versions')
    .select('*')
    .eq('script_id', scriptId);

  if (error) {
    console.error('[scriptVersions] loading the versions failed:', error);
    return [];
  }
  return ((data ?? []) as ScriptVersion[]).sort(
    (a, b) => compareVersions(b.version, a.version) || b.created_at.localeCompare(a.created_at)
  );
}

export interface ScriptBundle {
  script: Script;
  sections: ScriptSection[];
  branches: ScriptBranch[];
}

/**
 * A whole script in one go - what exporting and versioning both need.
 *
 * The pages each load their own slice for their own purpose; these two need
 * all three tables at once and only at the moment a menu is used, which is why
 * it is fetched here rather than kept in the header.
 */
export async function loadScriptBundle(
  scriptId: string,
  userId: string
): Promise<ScriptBundle | null> {
  const { data: script } = await db
    .from('scripts')
    .select('*')
    .eq('id', scriptId)
    .eq('user_id', userId)
    .maybeSingle();

  if (!script) return null;

  const { data: sections } = await db
    .from('script_sections')
    .select('*')
    .eq('script_id', scriptId)
    .order('section_order', { ascending: true });

  const { data: branches } = await db
    .from('script_branches')
    .select('*')
    .eq('script_id', scriptId)
    .order('position', { ascending: true });

  return {
    script: script as Script,
    sections: (sections ?? []) as ScriptSection[],
    branches: (branches ?? []) as ScriptBranch[]
  };
}

export interface CreateVersionInput {
  scriptId: string;
  userId: string;
  version: string;
  note?: string | null;
  snapshot: ScriptSnapshot;
  /** The Word file this round came from, if there was one. */
  file?: File | null;
}

/**
 * Writes the version row, stores the file, and points the script at it.
 *
 * The row is created first so the file can be named after it - the other way
 * round would need a second name that means nothing to anybody.
 */
export async function createVersion(input: CreateVersionInput): Promise<ScriptVersion | null> {
  const { data, error } = await db
    .from('script_versions')
    .insert({
      user_id: input.userId,
      script_id: input.scriptId,
      version: input.version,
      note: input.note?.trim() || null,
      snapshot: input.snapshot,
      file_name: input.file?.name ?? null,
      file_path: null
    })
    .select()
    .single();

  if (error || !data) {
    console.error('[scriptVersions] creating the version failed:', error);
    return null;
  }

  let row = data as ScriptVersion;

  if (input.file) {
    const path = scriptFilePath(input.scriptId, row.id, input.file.name);
    const stored = await uploadScriptFile(path, input.file, input.file.type);
    if (stored) {
      await db.from('script_versions').update({ file_path: stored }).eq('id', row.id);
      row = { ...row, file_path: stored };
    }
  }

  await db
    .from('scripts')
    .update({ current_version: input.version })
    .eq('id', input.scriptId);

  return row;
}

/* ------------------------------------------------------------------ apply --- */

/** Die Bedeutungen der Antworten, nach Abschnitt und Text - für `applySnapshot`. */
export function keptBranchOutcomes(branches: ScriptBranch[]): Map<string, string> {
  const kept = new Map<string, string>();
  for (const branch of branches) {
    if (branch.outcome) kept.set(`${branch.from_section_id}\u0000${branch.label}`, branch.outcome);
  }
  return kept;
}

export interface ApplySnapshotInput {
  scriptId: string;
  userId: string;
  snapshot: ScriptSnapshot;
  /** The script as it stands - what the snapshot is measured against. */
  sections: ScriptSection[];
  branches: ScriptBranch[];
}

/**
 * Replaces the passages and answers of a script with a snapshot's.
 *
 * Unchanged passages are updated in place and keep their id, which is what
 * keeps `learning_progress`, the attempts and the recordings attached to them.
 * Everything else is written afresh and starts at nothing - see the note at the
 * top for why that is the right trade and not laziness.
 */
export async function applySnapshot(
  input: ApplySnapshotInput
): Promise<{ ok: boolean; error?: string; rootId?: string }> {
  const current = snapshotFromRows(input.sections, input.branches);
  const diff = diffSnapshots(current, input.snapshot);

  const byId = new Map(input.sections.map((section) => [section.id, section]));
  const idByKey = new Map<string, string>();

  // Laid out before anything is written, so a new passage lands somewhere
  // readable instead of on top of the corner.
  const positions = layoutTree({
    sections: input.snapshot.sections.map((section, index) => ({
      id: section.key,
      section_order: index + 1
    })),
    branches: input.snapshot.branches.map((branch) => ({
      from_section_id: branch.from,
      to_section_id: branch.to
    })),
    rootId: input.snapshot.sections[0]?.key ?? null
  });

  for (const [index, section] of input.snapshot.sections.entries()) {
    const kept = diff.keep.get(section.key);
    const existing = kept ? byId.get(kept) : undefined;

    if (existing) {
      // The wording is identical, so only what surrounds it may have moved.
      const { error } = await db
        .from('script_sections')
        .update({
          section_order: index + 1,
          title: section.title || null,
          goal: section.goal || null,
          // Eine Fassung aus Word kennt keine Bedeutung - dann bleibt die alte.
          ...(section.outcome !== undefined ? { outcome: section.outcome } : {})
        })
        .eq('id', existing.id);
      if (error) return { ok: false, error: 'scripts.err.sectionUpdate' };
      idByKey.set(section.key, existing.id);
      continue;
    }

    const position = positions.get(section.key);
    const { data, error } = await db
      .from('script_sections')
      .insert({
        script_id: input.scriptId,
        section_order: index + 1,
        title: section.title || null,
        goal: section.goal || null,
        outcome: section.outcome ?? '',
        section_text: sanitizeText(section.text),
        pos_x: position?.x ?? null,
        pos_y: position?.y ?? null
      })
      .select()
      .single();

    if (error || !data) return { ok: false, error: 'scripts.err.sectionCreate' };
    idByKey.set(section.key, data.id);
  }

  // The answers are rewritten wholesale: their ends have moved, and an edge
  // whose target was replaced is not the same edge.
  // Was eine Antwort bedeutet, steht nicht in Word. Kommt eine Fassung ohne,
  // behält eine Antwort mit gleichem Text am gleichen Abschnitt ihre Bedeutung.
  const keptOutcomes = keptBranchOutcomes(input.branches);

  await db.from('script_branches').delete().eq('script_id', input.scriptId);

  for (const [index, branch] of input.snapshot.branches.entries()) {
    const from = idByKey.get(branch.from);
    const to = idByKey.get(branch.to);
    if (!from || !to) continue;
    await db.from('script_branches').insert({
      user_id: input.userId,
      script_id: input.scriptId,
      from_section_id: from,
      to_section_id: to,
      label: branch.label,
      position: index,
      outcome: branch.outcome ?? keptOutcomes.get(`${from}\u0000${branch.label}`) ?? ''
    });
  }

  // The root has to be set before the old rows go, or a moment exists in which
  // the script points at a passage that is not there any more.
  const rootId = idByKey.get(input.snapshot.sections[0]?.key ?? '');
  const patch: Partial<Script> = { root_section_id: rootId ?? null };
  if (input.snapshot.description !== undefined) patch.description = input.snapshot.description;
  await db.from('scripts').update(patch).eq('id', input.scriptId);

  const surviving = new Set(idByKey.values());
  for (const section of input.sections) {
    if (!surviving.has(section.id)) {
      await db.from('script_sections').delete().eq('id', section.id);
    }
  }

  return { ok: true, rootId: rootId ?? undefined };
}
