/**
 * Vollbild wie F11: die WebSuite deckt den ganzen Bildschirm. Esc beendet es; der Browser
 * meldet das mit `fullscreenchange`.
 */
let on = $state(false);
let listening = false;

function listen() {
  if (listening || typeof document === 'undefined') return;
  listening = true;
  document.addEventListener('fullscreenchange', () => (on = !!document.fullscreenElement));
}

export const fullscreen = {
  get possible(): boolean {
    return typeof document !== 'undefined' && document.fullscreenEnabled;
  },
  get on(): boolean {
    listen();
    return on;
  },
  toggle() {
    listen();
    if (document.fullscreenElement) void document.exitFullscreen();
    else void document.documentElement.requestFullscreen().catch(() => {});
  }
};
