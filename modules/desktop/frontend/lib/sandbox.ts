import { ownPath } from '#core/design/safeHref.ts';

/** Was eine fremde Seite im Fenster darf: Skripte, Formulare, eigene Kekse, neue Tabs - die App wegnavigieren nicht. */
export const FOREIGN_SANDBOX =
  'allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox allow-downloads allow-modals';
/** Zeigt die Adresse doch auf die App selbst, ohne `allow-same-origin`: mit beidem streifte sie die Sandbox ab. */
export const OWN_SANDBOX = 'allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-downloads allow-modals';

/** Die Sandbox für den Rahmen einer Adresse - eigene Herkunft nie mit `allow-same-origin`. */
export function linkSandbox(url: string | undefined, origin: string): string {
  return url && ownPath(url, origin) ? OWN_SANDBOX : FOREIGN_SANDBOX;
}
