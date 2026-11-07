/**
 * Ob dieser Server Aufgaben liefert (Administrator, Erweiterung erreichbar). Die Statusmarke an der
 * Glocke (`TasksStatus.svelte`) setzt es, die Liste im Glockenmenü (`TasksPanel.svelte`) liest es -
 * so fragt nur eine Stelle den Server und das Menü bleibt leer, wo es nichts zu zeigen gibt.
 */
export const tasksAvailable = $state({ on: false });
