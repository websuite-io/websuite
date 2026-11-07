/**
 * Die Frage „wirklich?" - einmal gestellt, einmal beantwortet.
 *
 * `window.confirm` blockiert den ganzen Tab und sieht nach Browser aus, nicht
 * nach dieser App. Der Ersatz braucht ein Versprechen statt eines
 * Rückgabewerts, damit die Aufrufstelle weiter von oben nach unten lesbar
 * bleibt:
 *
 *   if (!(await confirmAction({ … }))) return;
 *
 * Genau ein Platz, keine Warteschlange: solange der Dialog offen ist, liegt
 * der Rest der Seite im Hintergrund des Top Layers und ist `inert` - eine
 * zweite Frage kann gar nicht gestellt werden.
 */

export interface ConfirmRequest {
  /** Kurz und ohne Fragezeichen: „Skript löschen". */
  title: string;
  /** Ein Satz zur Folge - nicht die Frage noch einmal. */
  description: string;
  /** Das Verb, nicht „OK": „Löschen", „Verwerfen", „Ersetzen". */
  confirmLabel: string;
  cancelLabel?: string;
  /** Rot statt Markenfarbe, und der Fokus startet auf „Abbrechen". */
  destructive?: boolean;
}

interface OpenRequest extends ConfirmRequest {
  /**
   * Muss SYNCHRON im Klick laufen.
   *
   * An einer Stelle - dem Wechsel auf die Kamera in der Sprechübung - hängt
   * die Nutzergeste für `getUserMedia` an der Fortsetzung dieses Versprechens.
   * Die überlebt einen Microtask, aber keinen Timer: nichts davor awaiten,
   * nichts dazwischen animieren.
   */
  settle: (confirmed: boolean) => void;
}

export const confirmDialog = $state<{ request: OpenRequest | null }>({ request: null });

export function confirmAction(request: ConfirmRequest): Promise<boolean> {
  // Auf dem Server gibt es niemanden, der antworten könnte, und ein
  // Versprechen, das nie aufgelöst wird, hielte das Rendern an.
  if (typeof window === 'undefined') return Promise.resolve(false);

  if (confirmDialog.request) {
    console.warn('[confirmDialog] Es ist schon eine Frage offen.');
    return Promise.resolve(false);
  }

  return new Promise<boolean>((resolve) => {
    let settled = false;
    confirmDialog.request = {
      ...request,
      settle(confirmed) {
        // Klick und `close`-Ereignis können sich überholen; die erste Antwort
        // gilt, die zweite ist ein Nachhall.
        if (settled) return;
        settled = true;
        confirmDialog.request = null;
        resolve(confirmed);
      }
    };
  });
}
