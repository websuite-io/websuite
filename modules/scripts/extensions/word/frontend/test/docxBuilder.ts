import JSZip from 'jszip';

/**
 * A Word file built by hand, for the cases the real template does not cover.
 *
 * The template has no nested answers and no comments, and both are things the
 * import promises. Rather than keeping a second binary fixture around that
 * nobody can read in a diff, the document is written here in the few lines it
 * actually takes.
 */

export interface ParagraphSpec {
  text: string;
  /** Resolved style name, e.g. `heading 3` or `List Paragraph`. */
  style?: string;
  /** A list paragraph - an answer - at this level. */
  level?: number;
  /** Grey italic: the script's description, or a passage's goal. */
  grey?: boolean;
  /** A Word comment anchored in this paragraph. */
  comment?: string;
}

function esc(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

/** Word writes the range end under the paragraph and the reference inside a
 *  run - both are kept, because that is what a real document looks like. */
function commentMarkers(index: number): string {
  return (
    `<w:commentRangeEnd w:id="${index}"/>` +
    `<w:r><w:rPr/><w:commentReference w:id="${index}"/></w:r>`
  );
}

function paragraph(spec: ParagraphSpec, index: number): string {
  const props: string[] = [];
  if (spec.style) props.push(`<w:pStyle w:val="${styleId(spec.style)}"/>`);
  if (spec.level !== undefined) {
    props.push(`<w:numPr><w:ilvl w:val="${spec.level}"/><w:numId w:val="1"/></w:numPr>`);
  }

  const runProps = spec.grey ? '<w:i/><w:color w:val="808080"/>' : '';
  const runs = spec.text
    ? `<w:r><w:rPr>${runProps}</w:rPr>${spec.text
        .split('\n')
        .map((part) => `<w:t xml:space="preserve">${esc(part)}</w:t>`)
        .join('<w:br/>')}</w:r>`
    : '';

  const markers = spec.comment ? commentMarkers(index) : '';
  return `<w:p>${props.length ? `<w:pPr>${props.join('')}</w:pPr>` : ''}${runs}${markers}</w:p>`;
}

/** Word stores style ids as numbers and the readable name beside them, which
 *  is exactly the indirection the import has to resolve - so the fixture keeps
 *  it rather than making the ids readable. */
const STYLE_IDS = new Map<string, string>();
function styleId(name: string): string {
  const key = name.toLowerCase();
  if (!STYLE_IDS.has(key)) STYLE_IDS.set(key, String(900 + STYLE_IDS.size));
  return STYLE_IDS.get(key)!;
}

export async function buildDocx(paragraphs: ParagraphSpec[]): Promise<ArrayBuffer> {
  // Registers every id before the style sheet is written out.
  const body = paragraphs.map((spec, index) => paragraph(spec, index)).join('');

  const comments = paragraphs
    .map((spec, index) =>
      spec.comment
        ? `<w:comment w:id="${index}" w:author="Dustin"><w:p><w:r><w:t xml:space="preserve">${esc(spec.comment)}</w:t></w:r></w:p></w:comment>`
        : ''
    )
    .join('');

  const styles = [...STYLE_IDS.entries()]
    .map(
      ([name, id]) =>
        `<w:style w:type="paragraph" w:styleId="${id}"><w:name w:val="${esc(name)}"/></w:style>`
    )
    .join('');

  const zip = new JSZip();
  zip.file(
    '[Content_Types].xml',
    `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>`
  );
  zip.file(
    '_rels/.rels',
    `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>`
  );
  zip.file(
    'word/styles.xml',
    `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">${styles}</w:styles>`
  );
  if (comments) {
    zip.file(
      'word/comments.xml',
      `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">${comments}</w:comments>`
    );
  }
  zip.file(
    'word/document.xml',
    `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>${body}</w:body></w:document>`
  );

  return zip.generateAsync({ type: 'arraybuffer' });
}
