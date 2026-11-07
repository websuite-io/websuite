/**
 * Bausteine im Portal - Endpunkte für Kunden (`/api/portal/bausteine`) und fürs Team
 * (`/api/kundenportal-bausteine`). Was jemand sieht und ändern darf, prüft der Server.
 */

import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';
import type { Answer, Question, Section } from '#modules/projekte/public/index.ts';

export type ReleaseState = 'waiting' | 'sent';

/** Eine Zeile in „Fragen für Sie“. */
export interface QuestionsItem {
  id: string;
  name: string;
  state: ReleaseState;
  progress: { done: number; total: number };
  released_at: string;
  sent_at: string | null;
  project_id: string | null;
}

export interface PortalFile {
  id: string;
  question_id: string;
  name: string;
  size: number;
  content_type: string;
  url: string;
  /** Selbst hochgeladen - nur solche darf man entfernen. */
  own: boolean;
}

/** Ein freigegebener Baustein, wie der Kunde ihn sieht - nur freigegebene Fragen, ihre Antworten und Dateien. */
export interface PortalQuestions extends QuestionsItem {
  done: boolean;
  sections: Section[];
  questions: Question[];
  answers: Record<string, Answer>;
  files: PortalFile[];
}

/** Die Freigabe am Baustein, wie das Team sie sieht. */
export interface Release {
  question_ids: string[] | null;
  state: ReleaseState;
  released_at: string;
  released_by: string;
  sent_at: string | null;
}

async function call<T>(url: string, init: RequestInit = {}): Promise<T> {
  const method = init.method ?? 'GET';
  const headers: Record<string, string> = method === 'GET' ? {} : { 'X-CSRFToken': csrfToken() };
  if (typeof init.body === 'string') headers['Content-Type'] = 'application/json';
  const response = await apiFetch(url, { ...init, headers: { ...headers, ...(init.headers as Record<string, string>) } });
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

const PORTAL = '/api/portal/bausteine';
const TEAM = '/api/kundenportal-bausteine/assets';

export const loadQuestionsList = async () => (await call<{ items: QuestionsItem[] }>(PORTAL)).items;
export const loadQuestions = (id: string) => call<PortalQuestions>(`${PORTAL}/${id}`);
export const saveAnswers = (id: string, answers: Record<string, Answer>) =>
  call<PortalQuestions>(`${PORTAL}/${id}`, { method: 'PUT', body: JSON.stringify({ answers }) });
export const sendToTeam = (id: string) => call<PortalQuestions>(`${PORTAL}/${id}/send`, { method: 'POST', body: '{}' });

export async function uploadAnswerFiles(id: string, questionId: string, files: File[]): Promise<PortalFile[]> {
  const form = new FormData();
  form.append('question_id', questionId);
  for (const file of files) form.append('uploads', file);
  return call<PortalFile[]>(`${PORTAL}/${id}/files`, { method: 'POST', body: form });
}

export const removeAnswerFile = (id: string, fileId: string) =>
  call<{ deleted: number }>(`${PORTAL}/${id}/files/${fileId}`, { method: 'DELETE' });

export const loadRelease = async (assetId: string) => (await call<{ release: Release | null }>(`${TEAM}/${assetId}`)).release;
/** Freigeben - `mailed`: an wie viele Zugänge die Mail ging (0 ohne Mailserver, abgeschaltet oder gebremst). */
export const saveRelease = (assetId: string, questionIds: string[] | null) =>
  call<{ release: Release; mailed: number }>(`${TEAM}/${assetId}`, { method: 'PUT', body: JSON.stringify({ question_ids: questionIds }) });

/** Der Stand am Baustein für die Liste und die Karte im CRM. */
export interface ReleaseStand {
  state: ReleaseState;
  released_at: string;
  sent_at: string | null;
}

/** Der Stand vieler Bausteine auf einmal - nur die freigegebenen, die das Konto sieht. */
export const loadReleaseStates = async (ids: string[]) =>
  (await call<{ states: Record<string, ReleaseStand> }>(`/api/kundenportal-bausteine/states?ids=${encodeURIComponent(ids.join(','))}`)).states;
export const endRelease = (assetId: string) => call<{ deleted: number }>(`${TEAM}/${assetId}`, { method: 'DELETE' });
