import JSZip from 'jszip';
import {
  parseMarkup,
  titleWithVersion,
  walkScript,
  type ExportNode,
  type Script,
  type ScriptBranch,
  type ScriptSection
} from '#modules/scripts/public/index.ts';

/**
 * Ein Skript als Word-Datei (`scripts.word`, 1.0) - stand bis 1.0 in `lib/scriptExport.ts` des Moduls.
 *
 * Der Gang durch das Skript (`walkScript`) gehört dem Modul und steht in `public/`; hier steht nur,
 * wie daraus eine .docx wird, so wie die Vorlagen im Vertrieb aussehen.
 */

/* ------------------------------------------------------------------ word --- */

/** The colours of the templates, so an exported script and a handwritten one
 *  look like the same document. */
const BROWN = '994907';
const GREY = '808080';
const RED = 'FF0000';

/** Half-points, the unit Word measures type in. */
const SIZE_TITLE = 40;
const SIZE_HEADING = 28;
const SIZE_BODY = 24;
const SIZE_NOTE = 22;

function esc(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

interface RunStyle {
  bold?: boolean;
  italic?: boolean;
  underline?: boolean;
  color?: string;
  size?: number;
}

function runProps(style: RunStyle): string {
  return [
    '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/>',
    style.bold ? '<w:b/><w:bCs/>' : '',
    style.italic ? '<w:i/><w:iCs/>' : '',
    style.underline ? '<w:u w:val="single"/>' : '',
    style.color ? `<w:color w:val="${style.color}"/>` : '',
    style.size ? `<w:sz w:val="${style.size}"/><w:szCs w:val="${style.size}"/>` : ''
  ].join('');
}

/** A line break inside a paragraph is `w:br`, which is what `docxImport`
 *  reads back as a newline. */
function run(text: string, style: RunStyle): string {
  if (!text) return '';
  const body = text
    .split('\n')
    .map((part) => `<w:t xml:space="preserve">${esc(part)}</w:t>`)
    .join('<w:br/>');
  return `<w:r><w:rPr>${runProps(style)}</w:rPr>${body}</w:r>`;
}

function paragraph(runs: string, props = ''): string {
  return `<w:p>${props ? `<w:pPr>${props}</w:pPr>` : ''}${runs}</w:p>`;
}

/**
 * Spoken text as the templates colour it: the words in black, a stage
 * direction in brown, a blank to fill in red. The split is `parseMarkup`'s,
 * the same one the exercise uses - so what is red here is what is not graded
 * there.
 */
function markupRuns(text: string): string {
  return parseMarkup(text)
    .map((segment) => {
      if (segment.kind === 'note') {
        return run(segment.text, { bold: true, color: BROWN, size: SIZE_BODY });
      }
      if (segment.kind === 'slot') {
        return run(segment.text, { bold: true, color: RED, size: SIZE_BODY });
      }
      return run(segment.text, { bold: true, size: SIZE_BODY });
    })
    .join('');
}

const NUM_ID = 1;

function answerProps(level: number): string {
  return (
    '<w:pStyle w:val="ListParagraph"/>' +
    `<w:numPr><w:ilvl w:val="${level}"/><w:numId w:val="${NUM_ID}"/></w:numPr>` +
    `<w:ind w:left="${720 + level * 720}"/>`
  );
}

function bodyProps(level: number): string {
  return level < 0 ? '' : `<w:ind w:left="${720 + level * 720 + 360}"/>`;
}

function documentXml(nodes: ExportNode[], header: { title: string; description?: string | null }): string {
  const parts: string[] = [];

  parts.push(
    paragraph(
      run(header.title, { bold: true, underline: true, size: SIZE_TITLE }),
      '<w:pStyle w:val="Heading3"/><w:jc w:val="center"/>'
    )
  );

  const description = header.description?.trim();
  if (description) {
    for (const line of description.split('\n')) {
      parts.push(paragraph(run(line, { italic: true, color: GREY, size: SIZE_NOTE })));
    }
  }
  parts.push(paragraph(''));

  for (const node of nodes) {
    switch (node.kind) {
      case 'heading':
        parts.push(
          paragraph(run(node.title, { bold: true, underline: true, color: BROWN, size: SIZE_HEADING }))
        );
        break;
      case 'goal':
        parts.push(paragraph(run(node.text, { italic: true, color: GREY, size: SIZE_NOTE })));
        break;
      case 'body':
        parts.push(paragraph(markupRuns(node.text), bodyProps(node.level)));
        break;
      case 'answer':
        parts.push(
          paragraph(
            run(`${node.label}:`, {
              bold: true,
              underline: true,
              color: BROWN,
              size: SIZE_BODY
            }),
            answerProps(node.level)
          )
        );
        break;
      case 'blank':
        parts.push(paragraph(''));
        break;
    }
  }

  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>${parts.join('')}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1417" w:right="1417" w:bottom="1134" w:left="1417" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>`;
}

/**
 * Just enough of a style sheet.
 *
 * Only two names matter to anything but Word's own look: "heading 3" marks the
 * paragraph the import reads as the script's name, and "List Paragraph" is
 * what Word expects on a numbered paragraph.
 */
const STYLES_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style><w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:outlineLvl w:val="2"/><w:spacing w:before="240" w:after="240"/></w:pPr><w:rPr><w:b/><w:sz w:val="40"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:contextualSpacing/></w:pPr></w:style></w:styles>`;

/** The three bullets Word cycles through, written as the Symbol code points
 *  it uses itself: a filled dot, a hollow one, a square. */
const BULLETS = ['&#xF0B7;', 'o', '&#xF0A7;'];

/** Nine levels of bullets, which is more than any of these scripts nests. */
const NUMBERING_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>${Array.from(
  { length: 9 },
  (_, level) =>
    `<w:lvl w:ilvl="${level}"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="${BULLETS[level % 3]}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="${720 + level * 720}" w:hanging="360"/></w:pPr><w:rPr><w:rFonts w:ascii="Symbol" w:hAnsi="Symbol" w:hint="default"/></w:rPr></w:lvl>`
).join('')}</w:abstractNum><w:num w:numId="${NUM_ID}"><w:abstractNumId w:val="0"/></w:num></w:numbering>`;

const CONTENT_TYPES_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/></Types>`;

const ROOT_RELS_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>`;

const DOCUMENT_RELS_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/></Relationships>`;

export const DOCX_MIME =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

export async function scriptToDocx(
  script: Pick<Script, 'root_section_id' | 'title' | 'description' | 'current_version'>,
  sections: ScriptSection[],
  branches: ScriptBranch[]
): Promise<Blob> {
  const { nodes } = walkScript(script, sections, branches);

  const parts: Record<string, string> = {
    '[Content_Types].xml': CONTENT_TYPES_XML,
    '_rels/.rels': ROOT_RELS_XML,
    'word/_rels/document.xml.rels': DOCUMENT_RELS_XML,
    'word/styles.xml': STYLES_XML,
    'word/numbering.xml': NUMBERING_XML,
    'word/document.xml': documentXml(nodes, {
      title: titleWithVersion(script.title ?? '', script.current_version),
      description: script.description
    })
  };

  const zip = new JSZip();
  for (const [name, xml] of Object.entries(parts)) {
    // `createFolders: false` because Word writes no directory entries, and a
    // reader that expects XML behind every entry chokes on the empty ones.
    zip.file(name, xml, { createFolders: false });
  }

  // `arraybuffer` rather than `blob`: it is the one output jszip produces the
  // same way in the browser and under the test runner, and the mime type has
  // to be set here anyway.
  const buffer = await zip.generateAsync({ type: 'arraybuffer' });
  return new Blob([buffer], { type: DOCX_MIME });
}

