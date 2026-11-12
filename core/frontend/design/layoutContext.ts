/**
 * Gesetzt von `AppSidebarLayout` (Core): Rand und Breite kommen schon von dort, `PageShell` (Design) nimmt sie
 * nicht noch einmal. Der Schlüssel liegt im Core, damit ein eigenes Design denselben liest.
 */
export const IN_APP_LAYOUT = Symbol('in-app-layout');
