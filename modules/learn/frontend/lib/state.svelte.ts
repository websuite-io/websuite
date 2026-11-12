/**
 * Was Seitenleiste und Seiten von Learn gemeinsam brauchen: die sichtbaren Akademien mit Kursen und ob das Konto
 * Autor ist. Jede Seite ruft `refresh()` nach einer Änderung an der Gliederung.
 */
import { loadAcademies, type Academy } from '../api.ts';

export const learn = $state<{ academies: Academy[]; author: boolean; loaded: boolean; error: string }>({
  academies: [],
  author: false,
  loaded: false,
  error: ''
});

export async function refresh(): Promise<void> {
  try {
    const data = await loadAcademies();
    learn.academies = data.academies;
    learn.author = data.author;
    learn.error = '';
  } catch (error) {
    learn.error = error instanceof Error ? error.message : String(error);
  } finally {
    learn.loaded = true;
  }
}
