/**
 * Die öffentliche Schnittstelle des Dashboards im Frontend - für seine Erweiterungen (und Module mit
 * `dashboard` in `depends_on`). Alles andere in `modules/dashboard/` darf sich ohne Ankündigung ändern.
 */

// Zustände im Inhalt eines Widgets, für alle gleich (0.4): lädt, leer, fehlt etwas, Fehler.
export { default as WidgetNotice } from '../frontend/components/WidgetNotice.svelte';
export { CONNECTIONS_HREF } from '../frontend/lib/notice';
