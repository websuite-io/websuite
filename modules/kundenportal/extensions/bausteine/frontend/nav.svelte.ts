/**
 * Ob es Fragen für diesen Zugang gibt - der Eintrag „Fragen für Sie“ in der Seitenleiste des Portals steht
 * nur dann da (ohne `projekte.bausteine` liefert der Server keine). Einmal gefragt, beim ersten Zeichnen der
 * Leiste; `waiting` zählt die, die auf den Kunden warten (Zahl am Eintrag).
 */
import { loadQuestionsList } from './api';

export const nav = $state({ has: false, waiting: 0 });
let asked = false;

export function refreshNav(): void {
  loadQuestionsList()
    .then((items) => {
      nav.has = items.length > 0;
      nav.waiting = items.filter((item) => item.state === 'waiting').length;
    })
    .catch(() => {});
}

export function hasQuestions(): boolean {
  if (!asked) {
    asked = true;
    refreshNav();
  }
  return nav.has;
}
