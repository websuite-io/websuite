/**
 * Welche der fünf Diagrammfarben eine Kachel bekommt - fest aus ihrem Namen,
 * damit „CRM“ heute und morgen dieselbe Farbe hat. Kein Zufall, keine eigene
 * Palette: es sind die Tokens `--chart-1` … `--chart-5`.
 */
export function toneOf(key: string): number {
  let hash = 0;
  for (const char of key) hash = (hash * 31 + char.charCodeAt(0)) | 0;
  return (Math.abs(hash) % 5) + 1;
}

/**
 * Die Farbe einer App nach ihrem Platz in der Reihenfolge des App-Menüs -
 * benachbarte Apps unterscheiden sich so immer, was ein Hash bei zwei Apps
 * nicht verspricht. Begonnen wird mit `--chart-2`: `--chart-1` ist die
 * Akzentfarbe, und die steht schon auf jedem Knopf.
 */
export function toneOfIndex(index: number): number {
  return ((index + 1) % 5) + 1;
}
