import { db } from '#core/api/db.ts';
import { sanitizeText } from './errorDetection';
import type { ImportedScript } from './scriptImport';
import { layoutTree } from './treeLayout';
import type { Script, ScriptBranch, ScriptSection } from '../types';

/**
 * Ein Skript mit Abschnitten und Zweigen anlegen - aus einem Import, einer Vorlage oder einer Kopie.
 *
 * Stand bis 1.0 nur in der Importseite. Vorlagen (1.0) brauchen genau denselben Weg: die
 * vorläufigen Schlüssel der Abschnitte werden zu echten Kennungen, bevor ein Zweig geschrieben
 * werden kann, und der Baum wird vorher gelegt, damit er lesbar öffnet.
 */
export interface CreateOptions {
  title: string;
  description?: string | null;
  version?: string | null;
  tags?: string[];
  kind?: 'phone' | 'video';
  /** Eine eigene Vorlage anlegen statt eines Skripts. */
  isTemplate?: boolean;
  /** Ziele je Abschnittstitel - aus den grauen Zeilen einer Word-Datei. */
  goals?: Record<string, string>;
}

export interface CreatedScript {
  script: Script;
  /** Vorläufiger Schlüssel -> Kennung des Abschnitts. */
  idByKey: Map<string, string>;
}

export async function createScriptFromImport(
  parsed: ImportedScript,
  options: CreateOptions
): Promise<CreatedScript | null> {
  const { data: script, error } = await db
    .from('scripts')
    .insert({
      title: options.title,
      description: options.description?.trim() || null,
      current_version: options.version?.trim() || null,
      tags: options.tags ?? [],
      kind: options.kind ?? 'phone',
      is_template: options.isTemplate === true
    })
    .select()
    .single();
  if (error || !script) return null;

  const positions = layoutTree({
    sections: parsed.sections.map((section, index) => ({ id: section.key, section_order: index + 1 })),
    branches: parsed.branches.map((branch) => ({ from_section_id: branch.from, to_section_id: branch.to })),
    rootId: parsed.sections[0]?.key ?? null
  });

  const idByKey = new Map<string, string>();
  for (const [index, section] of parsed.sections.entries()) {
    const position = positions.get(section.key);
    const { data, error: sectionError } = await db
      .from('script_sections')
      .insert({
        script_id: script.id,
        section_order: index + 1,
        title: section.title || null,
        goal: section.goal || options.goals?.[section.title] || null,
        outcome: section.outcome ?? '',
        section_text: sanitizeText(section.text),
        pos_x: position?.x ?? null,
        pos_y: position?.y ?? null
      })
      .select()
      .single();
    if (sectionError || !data) return null;
    idByKey.set(section.key, data.id);
  }

  const branchRows = parsed.branches
    .map((branch, index) => ({
      script_id: script.id,
      from_section_id: idByKey.get(branch.from),
      to_section_id: idByKey.get(branch.to),
      label: branch.label,
      position: index,
      outcome: branch.outcome ?? ''
    }))
    .filter((row) => row.from_section_id && row.to_section_id);
  // Eine Anfrage für alle Zweige statt einer je Zweig.
  if (branchRows.length) await db.from('script_branches').insert(branchRows);

  const rootId = parsed.sections[0] ? idByKey.get(parsed.sections[0].key) : undefined;
  if (rootId) await db.from('scripts').update({ root_section_id: rootId }).eq('id', script.id);

  return { script: script as Script, idByKey };
}

/** Ein Skript aus der Datenbank in der Form des Imports - für Kopien und eigene Vorlagen. */
export function bundleToImport(
  title: string,
  sections: ScriptSection[],
  branches: ScriptBranch[],
  rootId?: string | null
): ImportedScript {
  // Der Einstieg zuerst: `createScriptFromImport` nimmt den ersten Abschnitt als Wurzel.
  const ordered = [...sections].sort((a, b) =>
    a.id === rootId ? -1 : b.id === rootId ? 1 : a.section_order - b.section_order
  );
  return {
    title,
    sections: ordered.map((section) => ({
      key: section.id,
      title: section.title ?? '',
      goal: section.goal ?? undefined,
      text: section.section_text ?? '',
      outcome: section.outcome ?? undefined
    })),
    branches: [...branches]
      .sort((a, b) => a.position - b.position)
      .map((branch) => ({
        from: branch.from_section_id,
        to: branch.to_section_id,
        label: branch.label,
        outcome: branch.outcome ?? undefined
      }))
  };
}

/**
 * Eine Kopie eines Skripts - als neues Skript aus einer eigenen Vorlage oder als Vorlage aus einem
 * Skript. Kopiert werden Text, Abschnitte und Zweige; Lernstand, Fassungen und Aufnahmen nicht.
 */
export async function copyScript(
  scriptId: string,
  options: { title: string; isTemplate: boolean }
): Promise<Script | null> {
  const [{ data: script }, { data: sections }, { data: branches }] = await Promise.all([
    db.from('scripts').select('*').eq('id', scriptId).maybeSingle(),
    db.from('script_sections').select('*').eq('script_id', scriptId).order('section_order'),
    db.from('script_branches').select('*').eq('script_id', scriptId)
  ]);
  if (!script) return null;
  const parsed = bundleToImport(
    options.title,
    (sections ?? []) as ScriptSection[],
    (branches ?? []) as ScriptBranch[],
    script.root_section_id
  );
  const created = await createScriptFromImport(parsed, {
    title: options.title,
    description: script.description,
    tags: script.tags ?? [],
    kind: script.kind ?? 'phone',
    isTemplate: options.isTemplate
  });
  return created?.script ?? null;
}
