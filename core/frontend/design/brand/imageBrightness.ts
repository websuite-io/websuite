/**
 * Wie hell ein Bild ist - für den Schleier über dem Hintergrundbild (`BackgroundImage`).
 *
 * Das Bild wird auf 16 × 16 Punkte verkleinert und die mittlere Helligkeit gemessen (Luma nach
 * Rec. 709, 0 bis 1). Die Bilder kommen vom eigenen Server (`/api/brand/file/…`), die
 * Leinwand bleibt also lesbar. Schlägt etwas fehl, gilt das Bild als hell - dann bleibt es beim
 * leichten Schleier wie bisher.
 */

/** Darunter gilt ein Bild als dunkel. */
export const DARK_BELOW = 0.45;

const cache = new Map<string, Promise<boolean>>();

/** Die mittlere Helligkeit aus RGBA-Punkten, 0 bis 1. */
export function meanLuma(pixels: ArrayLike<number>): number {
  let sum = 0;
  let count = 0;
  for (let i = 0; i + 3 < pixels.length; i += 4) {
    if (pixels[i + 3] === 0) continue;
    sum += 0.2126 * pixels[i] + 0.7152 * pixels[i + 1] + 0.0722 * pixels[i + 2];
    count += 1;
  }
  return count ? sum / count / 255 : 1;
}

export function imageIsDark(url: string): Promise<boolean> {
  let found = cache.get(url);
  if (!found) {
    found = new Promise<boolean>((resolve) => {
      const image = new Image();
      image.decoding = 'async';
      image.onload = () => {
        try {
          const canvas = document.createElement('canvas');
          canvas.width = 16;
          canvas.height = 16;
          const context = canvas.getContext('2d');
          if (!context) return resolve(false);
          context.drawImage(image, 0, 0, 16, 16);
          resolve(meanLuma(context.getImageData(0, 0, 16, 16).data) < DARK_BELOW);
        } catch {
          resolve(false);
        }
      };
      image.onerror = () => resolve(false);
      image.src = url;
    });
    cache.set(url, found);
  }
  return found;
}
