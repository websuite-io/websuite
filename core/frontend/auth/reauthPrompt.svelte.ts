/**
 * Noch einmal anmelden, wenn der Server es für eine heikle Aktion verlangt (`reauth_required`).
 *
 * `apiFetch` fragt hier nach, `ReauthHost.svelte` (in der Hülle) zeigt den Dialog. Mehrere
 * Anfragen zugleich teilen sich einen Dialog. Die Antwort sagt, ob es weitergeht.
 */

let pending = $state<Promise<boolean> | null>(null);
let resolver: ((ok: boolean) => void) | null = null;

export const reauthPrompt = {
  get open(): boolean {
    return pending !== null;
  },
  finish(ok: boolean): void {
    resolver?.(ok);
    resolver = null;
    pending = null;
  }
};

export function requestReauth(): Promise<boolean> {
  if (!pending) {
    pending = new Promise<boolean>((resolve) => (resolver = resolve));
  }
  return pending;
}
