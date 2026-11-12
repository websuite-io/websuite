import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages.ts';

/** Learn meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`. */
export function register(): void {
  modules.register({
    id: 'learn',
    label: 'learn.module.label',
    description: 'learn.description',
    icon: 'BookOpen',
    href: '/learn',
    order: 40,
    builtin: true,
    help: {
      '/learn': 'module/learn/hilfe/',
      '/learn/kurs/*': 'module/learn/hilfe/#kurse-anlegen',
      '/learn/lektion/*': 'module/learn/hilfe/#lernen'
    },
    backupLabels: {
      learn_academy: 'learn.backup.academies',
      learn_course: 'learn.backup.courses',
      learn_module: 'learn.backup.modules',
      learn_lesson: 'learn.backup.lessons',
      learn_progress: 'learn.backup.progress'
    },
    messages: { de, en }
  });
}
