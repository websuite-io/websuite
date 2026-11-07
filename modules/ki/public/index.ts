/**
 * Die öffentliche Schnittstelle der KI im Frontend - für Erweiterungen anderer Module mit `ki` in
 * `depends_on` ihrer `extension.json` (`tickets.ki`, `crm.ki`). Alles andere in `modules/ki/` darf
 * sich ohne Ankündigung ändern.
 *
 * `SuggestButton`: der Knopf „Vorschlag“ an einem Textfeld (KI 0.2). Ein Modul bietet neben seinem
 * Feld einen Platz an (`<Contributions name="<modul>.<feld>.assist" props={{ value, setValue,
 * context: { kind, id } }} />`); die Erweiterung füllt ihn mit diesem Knopf und nennt das Feld.
 * Den Kontext meldet sie am Server an (`modules/ki/public/__init__.py`, `register_context`).
 */

export { default as SuggestButton } from '../frontend/components/SuggestButton.svelte';

/**
 * Ein eigener Chat (KI 0.3): `ChatPanel` (Verlauf und Eingabe) mit einer `ChatSession`, die über
 * `transport` an einen eigenen Endpunkt spricht - etwa `kundenportal.ki` an `/api/portal/ki/ask`,
 * mit dem Verlauf im Rumpf, weil das Portal nichts am Server speichert. `Markdown` zeichnet eine
 * Antwort (ohne rohes HTML, ohne Bilder); `messageText` ist der Text einer Nachricht.
 */
export { default as ChatPanel } from '../frontend/components/ChatPanel.svelte';
export { default as Markdown } from '../frontend/components/Markdown.svelte';
export { ChatSession, type ChatTransport } from '../frontend/session.svelte';
export { messageText, type KiMessage } from '../frontend/chatText';

/** Was ein Platz `<modul>.<feld>.assist` an seine Beiträge gibt. */
export interface AssistProps {
  value: string;
  setValue: (value: string) => void;
  context: { kind: string; id: string };
}
