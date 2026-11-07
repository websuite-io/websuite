import { modules } from '#core/shell/registry.svelte.ts';
import { registerScriptExporter, registerScriptReader } from '#modules/scripts/public/index.ts';
import { scriptToDocx } from './docxExport';
import { docxToOutline } from './docxImport';
import { de, en } from './messages';

/**
 * Word - eine Erweiterung von „Skript üben“ (1.0): .docx lesen (Import, neue Fassung) und schreiben
 * (Export). Meldet Leser und Schreiber an den Plätzen des Moduls an (`documentFormats.ts`); ohne sie
 * kann das Modul Text (.md, .txt).
 */
export function register(): void {
  modules.register({
    id: 'scripts.word',
    label: 'scripts.word.label',
    description: 'scripts.word.description',
    icon: 'FileText',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'scripts',
    builtin: true,
    messages: { de, en }
  });
  registerScriptReader({
    id: 'scripts.word',
    extensions: ['.docx'],
    read: async (file) => docxToOutline(await file.arrayBuffer())
  });
  registerScriptExporter({ id: 'scripts.word', extension: 'docx', label: 'scripts.word.export', write: scriptToDocx });
}
