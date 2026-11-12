import { modules } from '#core/shell/registry.svelte.ts';
import ScriptSettingsTab from './components/ScriptSettingsTab.svelte';
import { scriptSettingsSpec } from './lib/settings';
import { de, en } from './messages';

/**
 * „Skript üben" meldet sich an.
 *
 * Das Gegenstück zu `ready()` in `modules/scripts/backend/apps.py` - dieselbe
 * Haltung, dieselbe Richtung: das Modul nennt sich der Plattform, nicht
 * umgekehrt. Vorher stand genau das als literales Markup im Wurzel-Layout.
 *
 * Mit dem Umbau nach dem White Paper bringt der Eintrag auch mit, was die
 * Plattform vorher selbst über dieses Modul wusste: den Reiter „Üben" auf der
 * Einstellungsseite und die Namen der Tabellen in der Sicherung.
 *
 * Seit Core 1.0 lässt sich das Modul als Paket installieren und deinstallieren
 * (`npm run pack -- scripts`); der Pfad bleibt `/scripts`, die Routen liegen in
 * `modules/scripts/routes/`.
 */
export function register(): void {
  modules.register({
    id: 'scripts',
    label: 'scripts.module.label',
    description: 'scripts.module.description',
    icon: 'FileText',
    href: '/scripts',
    settingsHref: '/scripts/einstellungen',
    // Erste Schritte (Core 1.3.8, Onboarding): erledigt per Prüfung in apps.py; anlegen lässt sich üben.
    onboarding: [
      { id: 'scripts.skript-anlegen', target: 'scripts.neu', title: 'scripts.onboarding.script', hint: 'scripts.onboarding.script.hint', href: '/scripts', practice: true, order: 10 },
      { id: 'scripts.einstellungen', title: 'scripts.onboarding.settings', hint: 'scripts.onboarding.settings.hint', href: '/scripts/einstellungen', admin: true, manual: true, order: 40 }
    ],
    order: 10,
    builtin: true,
    // Alle Texte des Moduls (seit 25.10.2026 die ganze Oberfläche, Deutsch und Englisch).
    messages: { de, en },
    // Nutzer-Hilfe (Core 1.3.8): „?“ in der Kopfzeile öffnet die passende Stelle in der Doku.
    help: {
      '/scripts': 'module/skript/hilfe/',
      '/scripts/import': 'module/skript/hilfe/#erstes-skript-in-5-minuten',
      '/scripts/practice': 'module/skript/hilfe/#lernplan',
      '/scripts/*/practice': 'module/skript/hilfe/#lernplan',
      '/scripts/*/audio-practice': 'module/skript/hilfe/#lernplan',
      '/scripts/*/master-practice': 'module/skript/hilfe/#lernplan',
      '/scripts/team': 'module/skript/hilfe/#lernstand-des-teams',
      '/scripts/einstellungen': 'module/skript/hilfe/#einstellungen'
    },
    children: [
      { label: 'scripts.module.due', href: '/scripts/practice' },
      // Die Einstellungen der App stehen in der App, nicht in denen der Plattform.
      { label: 'scripts.module.settings', href: '/scripts/einstellungen' }
    ],
    settings: {
      spec: scriptSettingsSpec,
      component: ScriptSettingsTab
    },
    backupLabels: {
      scripts: 'scripts.backup.scripts',
      script_sections: 'scripts.backup.script_sections',
      script_branches: 'scripts.backup.script_branches',
      script_open_answers: 'scripts.backup.script_open_answers',
      learning_progress: 'scripts.backup.learning_progress',
      practice_attempts: 'scripts.backup.practice_attempts',
      audio_recordings: 'scripts.backup.audio_recordings',
      video_recordings: 'scripts.backup.video_recordings',
      script_versions: 'scripts.backup.script_versions',
      delivery_runs: 'scripts.backup.delivery_runs',
      script_runs: 'scripts.backup.script_runs',
      script_learning: 'scripts.backup.script_learning'
    },
    widgets: [
      {
        type: 'scripts.due',
        title: 'scripts.module.due',
        description: 'scripts.module.dueWidget',
        icon: 'FileText',
        category: 'kpi',
        sizes: ['s', 'm'],
        load: () => import('./widgets/DueWidget.svelte'),
        href: '/scripts',
        multiple: false
      }
    ]
  });
}
