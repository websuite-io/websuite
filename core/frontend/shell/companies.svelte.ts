import { get } from 'svelte/store';
import { currentUser } from '#core/auth/auth.ts';
import { ALL, chooseCompany, loadCompanies, type CompaniesOverview, type CompanyInfo } from '#core/api/companies.ts';

/**
 * Die Unternehmen des Kontos und das gewählte (Core 1.3.5) - einmal geladen und geteilt: der
 * Umschalter in der Kopfzeile, die Spalte „Unternehmen“ der Datentabelle, die Formulare beim Anlegen.
 *
 * Wer zu einem Unternehmen gehört, sieht nichts davon - alles wie vorher. Ab zwei gibt es den
 * Umschalter und „Alle“. Ein Wechsel lädt die Seite neu: jede Liste jedes Moduls liest danach mit der
 * neuen Wahl, ohne dass ein Modul davon wissen muss.
 */
let overview = $state<CompaniesOverview | null>(null);
let loadedFor: unknown = undefined;
let pending: Promise<CompaniesOverview | null> | null = null;

export const companies = {
  get list(): CompanyInfo[] {
    return overview?.companies ?? [];
  },
  /** `"all"` oder die Kennung des gewählten. */
  get active(): string {
    return overview?.active ?? ALL;
  },
  get home(): string | null {
    return overview?.home ?? null;
  },
  /** Zwei oder mehr: der Umschalter steht in der Kopfzeile. */
  get several(): boolean {
    return this.list.length > 1;
  },
  /** „Alle“ gewählt (bei mehreren) - dann zeigen Listen die Spalte „Unternehmen“. */
  get all(): boolean {
    return this.several && this.active === ALL;
  },
  /** Das gewählte Unternehmen - `undefined` unter „Alle“. */
  get current(): CompanyInfo | undefined {
    return this.list.find((company) => company.id === this.active);
  },
  byId(id: unknown): CompanyInfo | undefined {
    return this.list.find((company) => company.id === id);
  },
  ensure(): void {
    const user = get(currentUser);
    if (typeof window === 'undefined' || !user || user.portal) return;
    if (overview === null || loadedFor !== user.id) void this.load();
  },
  load(): Promise<CompaniesOverview | null> {
    const user = get(currentUser);
    if (loadedFor !== user?.id) pending = null;
    loadedFor = user?.id;
    pending ??= loadCompanies()
      .then((found) => (overview = found))
      .catch(() => {
        pending = null;
        return overview;
      });
    return pending;
  },
  /** Wählen und neu laden - danach liest jede Seite mit der neuen Wahl. */
  async choose(id: string): Promise<void> {
    overview = await chooseCompany(id);
    window.location.reload();
  },
  /** Nach einer Änderung unter Einstellungen → Unternehmen. */
  reload(): Promise<CompaniesOverview | null> {
    pending = null;
    return this.load();
  }
};
