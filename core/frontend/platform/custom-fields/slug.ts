/**
 * Aus einer Bezeichnung einen technischen Namen machen: `Kundennummer (alt)` → `kundennummer_alt`.
 * Umlaute ausgeschrieben, alles andere zu `_`, höchstens `max` Zeichen.
 */
export function slug(label: string, max = 38): string {
  const out = label
    .toLowerCase()
    .replace(/ä/g, 'ae')
    .replace(/ö/g, 'oe')
    .replace(/ü/g, 'ue')
    .replace(/ß/g, 'ss')
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, max)
    .replace(/_+$/g, '');
  return out;
}

/** Der Name eines Zusatzfelds zu seiner Bezeichnung - `x_` davor. */
export function fieldName(label: string): string {
  const base = slug(label);
  return base ? `x_${base}` : '';
}
