import Close from "./dialog-close.svelte";
import Content from "./dialog-content.svelte";
import Description from "./dialog-description.svelte";
import Footer from "./dialog-footer.svelte";
import Header from "./dialog-header.svelte";
import Overlay from "./dialog-overlay.svelte";
import Portal from "./dialog-portal.svelte";
import Title from "./dialog-title.svelte";
import Trigger from "./dialog-trigger.svelte";
import Root from "./dialog.svelte";

/*
 * Zwei Dinge in einem Ordner: der Dialog von shadcn-svelte (seit Core 1.0.1, für
 * `command` und die Widget-Einstellungen) und der eigene `ConfirmDialog` für
 * „wirklich?". Den shadcn-Dialog nachzuholen hätte früher diese Datei
 * überschrieben - deshalb stehen hier beide Exporte von Hand.
 */
export { default as ConfirmDialog } from "./confirm-dialog.svelte";

export {
	Root,
	Title,
	Portal,
	Footer,
	Header,
	Trigger,
	Overlay,
	Content,
	Description,
	Close,
	//
	Root as Dialog,
	Title as DialogTitle,
	Portal as DialogPortal,
	Footer as DialogFooter,
	Header as DialogHeader,
	Trigger as DialogTrigger,
	Overlay as DialogOverlay,
	Content as DialogContent,
	Description as DialogDescription,
	Close as DialogClose,
};
