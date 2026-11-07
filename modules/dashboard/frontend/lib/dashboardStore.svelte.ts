import { loadSettings, saveSettings } from '#core/api/account.ts';
import type { RegisteredWidget, WidgetMove } from '#core/shell/widgets.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { toast } from 'svelte-sonner';
import { parseState, replaceBoard, type Board, type DashboardState } from './layout';

/**
 * Der Zustand eines Dashboards im Browser - laden, ändern, verzögert speichern.
 *
 * Gespeichert wird am Konto, als Einstellungen des Moduls `dashboard`
 * (`/api/settings`, Modul-Einstellungen). Keine eigene Tabelle: die Anordnung
 * gehört dem Konto wie seine Helligkeit, und die Sicherung nimmt sie damit von
 * selbst mit.
 *
 * Gespeichert wird eine Dreiviertelsekunde nach der letzten Änderung - beim
 * Ziehen ändert sich die Reihenfolge laufend, und jede Zwischenstellung zu
 * speichern hiesse ein Dutzend Anfragen je Handgriff.
 */

const MODULE = 'dashboard';
const SAVE_DELAY_MS = 750;

class DashboardStore {
  state = $state<DashboardState | null>(null);
  error = $state('');
  saving = $state(false);
  editing = $state(false);
  /**
   * Noch nichts gespeichert - das Konto sieht eine Vorlage (die Vorgabe seiner Gruppe oder „Übersicht“).
   * Solange das gilt, folgt die Startseite der Vorgabe, wenn ein Administrator sie ändert; die erste
   * eigene Änderung speichert und beendet das.
   */
  fresh = $state(false);

  private timer: ReturnType<typeof setTimeout> | null = null;

  get board(): Board | null {
    const s = this.state;
    return s?.boards.find((b) => b.id === s.active) ?? s?.boards[0] ?? null;
  }

  async load(available: RegisteredWidget[], moves: WidgetMove[] = []): Promise<void> {
    const settings = (await loadSettings()) as { modules?: Record<string, unknown> } | null;
    if (!settings) {
      this.error = t('dashboard.error.load');
      // Trotzdem etwas zeigen - die Vorlage, ungespeichert.
      this.state = parseState(null, available);
      return;
    }
    this.error = '';
    const saved = settings.modules?.[MODULE] as { boards?: unknown[] } | undefined;
    this.fresh = !saved || !Array.isArray(saved.boards) || saved.boards.length === 0;
    this.state = parseState(saved, available, moves);
  }

  /** Eine Anordnung zeigen, ohne zu speichern - die Vorgabe der Gruppe für ein neues Konto. */
  show(next: DashboardState): void {
    this.state = next;
  }

  /** Den ganzen Zustand ersetzen und speichern. */
  set(next: DashboardState): void {
    this.state = next;
    this.fresh = false;
    this.scheduleSave();
  }

  /** Die aktive Seite ersetzen und speichern. */
  updateBoard(board: Board): void {
    if (!this.state) return;
    this.set(replaceBoard(this.state, board));
  }

  private scheduleSave(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.save(), SAVE_DELAY_MS);
  }

  /** Sofort speichern - etwa beim Verlassen des Bearbeitungsmodus. `false`: nicht gespeichert. */
  async flush(): Promise<boolean> {
    if (!this.timer) return true;
    clearTimeout(this.timer);
    this.timer = null;
    return this.save();
  }

  /** Ein Fehler beim Speichern ist die Meldung zu einer Aktion - ein Toast, kein Kasten in der Seite. */
  private async save(): Promise<boolean> {
    this.timer = null;
    if (!this.state) return true;
    this.saving = true;
    // `$state.snapshot`: das Proxy-Objekt nicht als solches verschicken.
    const result = await saveSettings({ modules: { [MODULE]: $state.snapshot(this.state) } });
    this.saving = false;
    if (!result.ok) toast.error(t('dashboard.error.save'), { description: result.message });
    return result.ok;
  }
}

export const dashboard = new DashboardStore();
