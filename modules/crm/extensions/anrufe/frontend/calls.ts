import { csrfToken } from '#core/api/csrf.ts';
import { db } from '#core/api/db.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Anrufe (`crm.anrufe`): Typen und das Speichern eines Gesprächs. Gespeichert wird am Server in
 * einem Zug (`extensions/anrufe/backend/api.py`) - dort entsteht aus dem Ergebnis im Skript auch
 * der neue Status.
 */

export interface CallType {
  id: string;
  name: string;
  position: number;
  /** Ergebnis aus dem Skript (`appointment` …) -> Status des CRM. */
  outcome_status: Record<string, string>;
}

/** Warum niemand dran war - wie `calls.NOT_REACHED` am Server. */
export const NOT_REACHED = [
  { value: 'voicemail', labelKey: 'crm.call.reason.voicemail' },
  { value: 'busy', labelKey: 'crm.call.reason.busy' },
  { value: 'wrong_number', labelKey: 'crm.call.reason.wrongNumber' },
  { value: 'call_later', labelKey: 'crm.call.reason.callLater' }
] as const;

export interface CallDraft {
  /** Wer angerufen wurde: die Organisation (seit CRM 0.9 ohne Lead), auf Wunsch eine Person darin. */
  organization_id: string;
  contact_id?: string;
  call_type_id: string | null;
  reached: boolean;
  not_reached_reason?: string;
  outcomes?: string[];
  status?: string;
  occurred_at: string;
  duration_seconds: number;
  script_id?: string | null;
  script_title?: string;
  path?: string[];
  answers?: { section_id: string; text: string }[];
  notes?: string;
}

export interface CallSaved {
  activity_id: string;
  status_from: string;
  status_to: string;
  appointment: boolean | null;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export async function loadCallTypes(): Promise<CallType[]> {
  const { data, error } = await db.from('crm_call_types').select('*').order('position');
  if (error) throw new Error(error.message);
  return (data ?? []) as CallType[];
}

export const createCallType = async (name: string) => parsed<CallType>(await apiFetch('/api/crm/anrufe/call-types', json('POST', { name })));
export const updateCallType = async (id: string, change: Partial<Omit<CallType, 'id'>>) =>
  parsed<CallType>(await apiFetch(`/api/crm/anrufe/call-types/${encodeURIComponent(id)}`, json('PUT', change)));
export const deleteCallType = async (id: string) =>
  parsed<{ ok: boolean }>(await apiFetch(`/api/crm/anrufe/call-types/${encodeURIComponent(id)}`, json('DELETE')));

export const saveCall = async (draft: CallDraft) => parsed<CallSaved>(await apiFetch('/api/crm/anrufe/calls', json('POST', draft)));
