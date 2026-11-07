/** Ein Projekt, wie `projekte_projects` es liefert (`backend/tables.py`). */
export interface Project {
  id: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  number: number | null;
  /** `O12P1001PR3` - nach dem ID-Schema des CRM; `PR{n}` zählt über alle Projekte. */
  display_id: string;
  closed_at: string | null;
  name: string;
  description: string;
  status: string;
  start_date: string | null;
  due_date: string | null;
  owner_id: number | null;
  organization_id: string | null;
  organization_name: string | null;
  /** Das Unternehmen (Core 1.3.5) - beim Anlegen unter „Alle“ wählbar, danach fest. */
  company_id?: string;
  company_name?: string;
  organization_display_id: string | null;
  /** Sieht der Kunde es im Kunden-Portal? */
  portal_visible: boolean;
  /** Das Produkt aus den Leistungen - nur die Kennung (Erweiterung `projekte.leistungen`). */
  product_id: string | null;
  /** Das Projekt „Support“ der Organisation - dort landen Tickets ohne Projekt. */
  support: boolean;
}

export interface Milestone {
  id: string;
  project_id: string;
  title: string;
  due_date: string | null;
  done: boolean;
  position: number;
  /** Sieht der Kunde ihn im Portal (bei freigegebenem Projekt)? Vorgabe an. */
  portal_visible: boolean;
}

/** Spalte im Board - muss zu `Task.STATUSES` in `backend/models.py` passen. */
export type TaskStatus = 'open' | 'in_progress' | 'waiting' | 'done';

export interface Task {
  id: string;
  project_id: string;
  milestone_id: string | null;
  title: string;
  description: string;
  done: boolean;
  done_at: string | null;
  assigned_to_id: number | null;
  due_date: string | null;
  position: number;
  status: TaskStatus;
  start_date: string | null;
  /** Sieht der Kunde die Aufgabe im Portal (Titel, Stand, Frist)? Vorgabe aus. */
  portal_visible: boolean;
  /** Abgeleitet - für „Meine Aufgaben“. */
  project_name?: string;
  project_display_id?: string;
  project_status?: string;
}

/** Ein Kommentar an einer Aufgabe - nur für das Team. */
export interface TaskComment {
  id: string;
  user_id: number | null;
  created_at: string;
  task_id: string;
  body: string;
}

/** Eine Datei an einer Aufgabe (0.9) - im Portal nur mit `portal_visible` an einer freigegebenen Aufgabe. */
export interface TaskAttachment {
  id: string;
  task_id: string;
  name: string;
  size: number;
  content_type: string;
  user_id: number | null;
  created_at: string;
  portal_visible: boolean;
  url: string;
}

/** Welche Meldungen der Glocke das eigene Konto bekommt (0.9). */
export interface NotifySettings {
  assigned: boolean;
  commented: boolean;
  due: boolean;
}

export interface TemplateTask {
  title: string;
  description: string;
  offset_days: number | null;
}

/** Ein Eintrag einer Vorlage: ein Meilenstein (ohne Titel: Aufgaben ohne Meilenstein). */
export interface TemplateItem {
  title: string;
  offset_days: number | null;
  portal_visible: boolean;
  tasks: TemplateTask[];
  /** Was Erweiterungen an den Meilenstein hängen (Platz `projekte.template.milestone`, etwa die Bausteine). */
  ext?: Record<string, unknown>;
}

export interface ProjectTemplate {
  id: string;
  name: string;
  description: string;
  product_id: string | null;
  items: TemplateItem[];
  updated_at: string;
  company_id?: string;
  company_name?: string;
}

export interface TeamMember {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
}

/** Fortschritt eines Projekts: erledigte und alle Aufgaben. */
export interface Progress {
  done: number;
  total: number;
}
