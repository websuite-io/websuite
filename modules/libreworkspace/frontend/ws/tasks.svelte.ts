import { t } from '#core/i18n/i18n.svelte.ts';
import { getTasks, type TaskSummary } from '#modules/libreworkspace/frontend/ws/api/client.ts';
import { goto } from '$app/navigation';
import { windowManager } from '#core/shell/windowManager.svelte.ts';

/**
 * Shared view of the server's task queue.
 *
 * The status bar and the task centre live in different windows, so neither can
 * own the data. Both read this store instead, which is also what lets the app
 * list notice on its own that an installation has finished.
 *
 * Polling only runs while something is queued or running: an idle queue never
 * changes by itself, and the endpoint walks three directories per call.
 */
const POLL_MS = 3000;
/** Ohne laufende Aufgaben, solange jemand zusieht (das Aufgaben-Symbol in der Kopfzeile). */
const IDLE_MS = 15000;

class TaskStore {
	tasks = $state<TaskSummary[]>([]);
	/** Which task the centre shows expanded; set when an action is started. */
	selected = $state<string | null>(null);
	loading = $state(false);
	error = $state<string | null>(null);

	/** Only administrators may read the queue; for everyone else this stays off. */
	private allowed = false;
	private timer: ReturnType<typeof setTimeout> | undefined;
	private watchers = 0;

	readonly active = $derived(this.tasks.filter((t) => t.status !== 'completed'));

	get runningCount(): number {
		return this.active.length;
	}

	enable(allowed: boolean) {
		this.allowed = allowed;
		if (allowed) void this.refresh();
		else this.stop();
	}

	async refresh() {
		if (!this.allowed) return;
		this.loading = this.tasks.length === 0;
		try {
			this.tasks = (await getTasks()).tasks;
			this.error = null;
		} catch (e) {
			this.error = e instanceof Error ? t(e.message) : String(e);
		} finally {
			this.loading = false;
			this.schedule();
		}
	}

	/**
	 * A self-rescheduling timeout rather than an interval: a slow response must
	 * not queue up further requests behind it.
	 */
	private schedule() {
		this.stop();
		if (!this.allowed) return;
		if (this.active.length > 0) this.timer = setTimeout(() => void this.refresh(), POLL_MS);
		// Auch ohne laufende Aufgaben ab und zu fragen, solange jemand zusieht -
		// sonst bemerkte das Symbol eine neue Aufgabe erst nach dem Neuladen.
		else if (this.watchers > 0) this.timer = setTimeout(() => void this.refresh(), IDLE_MS);
	}

	/** Zusehen (etwa das Aufgaben-Symbol): fragt dann auch im Leerlauf. Gibt das Ende zurück. */
	watch(): () => void {
		this.watchers += 1;
		this.enable(true);
		return () => {
			this.watchers = Math.max(0, this.watchers - 1);
		};
	}

	/** Called after starting an action, so the new task shows up at once. */
	select(id: string | null) {
		this.selected = id;
		void this.refresh();
	}

	stop() {
		clearTimeout(this.timer);
		this.timer = undefined;
	}
}

export const taskStore = new TaskStore();

/**
 * Das Aufgaben-Center öffnen - als Fenster (Fensterart `libreworkspace.tasks`),
 * wenn ein Modul Fenster zeichnet, sonst als Seite.
 */
export function openTaskCenter(taskId?: string | null) {
	if (taskId !== undefined) taskStore.select(taskId);
	if (!windowManager.available) {
		void goto('/libreworkspace/aufgaben');
		return;
	}
	windowManager.open({ id: 'libreworkspace-tasks', kind: 'libreworkspace.tasks', title: t('libreworkspace.ui.aufgaben') });
}

/**
 * Eine App öffnen - Übersicht, Aktionen, automatische Updates. Als Fenster
 * (Fensterart `libreworkspace.app`), sonst als Seite.
 */
export function openApp(app: { id: string; name?: string; installed?: boolean }) {
	if (!windowManager.available) {
		void goto(`/libreworkspace/app/${encodeURIComponent(app.id)}`);
		return;
	}
	windowManager.open({
		id: `libreworkspace-app-${app.id}`,
		kind: 'libreworkspace.app',
		title: app.name || app.id,
		params: { appId: app.id },
		width: app.installed === false ? 640 : 1040,
		height: app.installed === false ? 460 : 660
	});
}
