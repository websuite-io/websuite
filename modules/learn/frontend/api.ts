/** Learn im Browser - Gegenstück: `modules/learn/backend/api.py`. */
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { BlockDoc } from '#core/editor/schema.ts';

export interface CourseCard {
  id: string;
  academy: string;
  title: string;
  summary: string;
  position: number;
  owner: boolean;
  editable: boolean;
  /** Veröffentlichte Lektionen, die das Konto sieht. */
  lessons: number;
  /** Davon abgehakt. */
  done: number;
}

export interface Academy {
  id: string;
  title: string;
  position: number;
  courses: CourseCard[];
}

export type Status = 'draft' | 'published';

export interface LessonRow {
  id: string;
  module: string;
  title: string;
  summary: string;
  status: Status;
  position: number;
  done: boolean;
  /** Das erste Bild der Lektion (Kennung in der Ablage des Core) - Vorschaubild der Karte. */
  image: string | null;
}

export interface ModuleRow {
  id: string;
  title: string;
  position: number;
  lessons: LessonRow[];
}

export interface Tree {
  course: CourseCard;
  modules: ModuleRow[];
}

export interface Brief {
  id: string;
  title: string;
}

export interface Lesson {
  id: string;
  title: string;
  summary: string;
  status: Status;
  content: BlockDoc;
  revision: number;
  editable: boolean;
  updated_at: string | null;
  course: Brief;
  module: Brief;
  done: boolean;
  previous: Brief | null;
  next: Brief | null;
  previous_module: (Brief & { lesson: string | null }) | null;
  next_module: (Brief & { lesson: string | null }) | null;
}

/** Ein Fehler mit Status - 404 und 409 behandeln die Seiten eigens. */
export class LearnError extends Error {
  constructor(message: string, readonly status: number, readonly data: unknown = null) {
    super(message);
  }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase();
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  if (method !== 'GET') headers['X-CSRFToken'] = csrfToken();
  if (init.body !== undefined) headers['Content-Type'] = 'application/json';
  const response = await apiFetch(`/api/learn${path}`, { ...init, headers });
  if (response.status === 204) return undefined as T;
  const data = await readJson<T>(response);
  if (!response.ok) throw new LearnError(failureMessage(response, data), response.status, data);
  return data as T;
}

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export const loadAcademies = () => call<{ author: boolean; academies: Academy[] }>('/academies');
export const createAcademy = (title: string) => call<Academy>('/academies', json('POST', { title }));
export const renameAcademy = (id: string, title: string) => call<Brief>(`/academies/${id}`, json('PATCH', { title }));
export const deleteAcademy = (id: string) => call<void>(`/academies/${id}`, { method: 'DELETE' });

export const createCourse = (academy: string, title: string) => call<CourseCard>('/courses', json('POST', { academy, title }));
export const changeCourse = (id: string, patch: { title?: string; summary?: string }) =>
  call<CourseCard>(`/courses/${id}`, json('PATCH', patch));
export const deleteCourse = (id: string) => call<void>(`/courses/${id}`, { method: 'DELETE' });
export const moveCourse = (id: string, index: number) => call<{ order: string[] }>(`/courses/${id}/move`, json('POST', { index }));
export const loadTree = (id: string) => call<Tree>(`/courses/${id}/tree`);

export const createModule = (course: string, title: string) => call<ModuleRow>('/modules', json('POST', { course, title }));
export const renameModule = (id: string, title: string) => call<Brief>(`/modules/${id}`, json('PATCH', { title }));
export const deleteModule = (id: string) => call<void>(`/modules/${id}`, { method: 'DELETE' });
export const moveModule = (id: string, index: number) => call<{ order: string[] }>(`/modules/${id}/move`, json('POST', { index }));

export const createLesson = (module: string, title: string) => call<LessonRow>('/lessons', json('POST', { module, title }));
export const changeLesson = (id: string, patch: { title?: string; summary?: string; status?: Status }) =>
  call<LessonRow>(`/lessons/${id}`, json('PATCH', patch));
export const deleteLesson = (id: string) => call<void>(`/lessons/${id}`, { method: 'DELETE' });
export const moveLesson = (id: string, index: number, module?: string) =>
  call<{ module: string; order: string[] }>(`/lessons/${id}/move`, json('POST', { index, module }));

export const loadLesson = (id: string) => call<Lesson>(`/lessons/${id}`);
export const saveContent = (id: string, content: BlockDoc, revision: number) =>
  call<{ revision: number; content: BlockDoc; updated_at: string }>(`/lessons/${id}/content`, json('PUT', { content, revision }));
export const markDone = (id: string, done: boolean) =>
  call<void>(`/lessons/${id}/progress`, { method: done ? 'PUT' : 'DELETE' });

/** Der Ort der Medien einer Lektion in der Ablage des Core - wie `access.lesson_place` am Server. */
export const lessonPlace = (id: string) => `learn.lesson:${id}`;
