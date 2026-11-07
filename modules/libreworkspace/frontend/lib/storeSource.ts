import { t } from '#core/i18n/i18n.svelte.ts';
import { StoreConfirmError, lastStep, type StoreItem, type StoreSource } from '#core/shell/store.ts';
import { getApps, getTask, getTasks, runAppAction, type InstallableApp } from '#modules/libreworkspace/frontend/ws/api/client.ts';
import { describeShortfall, formatMb, hardwareWarning } from '#modules/libreworkspace/frontend/ws/hardware.ts';
import { openApp, taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';
import { appIconUrl, loadStatus } from './api';

/**
 * Die Apps des Servers als Quelle im Store - der Katalog von Libre Workspace
 * (Nextcloud, Matrix, Addons …). Nur angemeldet, solange dieses Modul
 * eingeschaltet ist; der Store kennt libreworkspace nicht.
 *
 * Installiert wird als Aufgabe auf dem Server, ohne Neustart von modulstack.app.
 * Fehlt dem Server Arbeitsspeicher oder Platz, fragt der Store nach
 * (`StoreConfirmError`) und versucht es mit `force` noch einmal.
 */

function toItem(app: InstallableApp): StoreItem {
  const requirements = [
    app.ram_mb ? t('libreworkspace.ws.store.ram', { size: formatMb(app.ram_mb) }) : '',
    app.disk_mb ? t('libreworkspace.ws.store.disk', { size: formatMb(app.disk_mb) }) : ''
  ].filter(Boolean);
  const failed = app.last_task && !app.last_task.success;
  return {
    key: app.id,
    kind: 'server-app',
    label: app.name,
    summary: app.description,
    description: app.description + (failed ? '\n\n' + t('libreworkspace.ws.store.lastTaskFailed') : ''),
    // Das echte Symbol über die Erweiterung; lädt es nicht, zeigt der Store „Server“.
    iconUrl: appIconUrl(app.id),
    icon: 'Server',
    category: app.source === 'addon' ? t('libreworkspace.ws.apps.scopeAddons') : 'Libre Workspace',
    author: app.author || undefined,
    homepage: app.homepage || undefined,
    version: app.version || undefined,
    installedVersion: app.installed ? app.version || '✓' : null,
    state: app.busy ? 'busy' : app.installed ? 'installed' : 'available',
    requirements,
    featured: app.system_module && !app.installed
  };
}

export const serverAppsSource: StoreSource = {
  id: 'libreworkspace.apps',
  label: 'libreworkspace.store.label',
  kinds: ['server-app'],

  async load() {
    // Mit Katalog: der Store will auch, was noch nicht installiert ist. Der
    // erste Abruf dauert (Libre Workspace fragt apt) - danach liegt er im Cache.
    const data = await getApps(true);
    return data.apps.filter((a) => !a.custom_app || a.installed).map(toItem);
  },

  async install(item, options) {
    try {
      const result = await runAppAction(item.key, 'install', options?.force ?? false);
      taskStore.enable(true);
      return {
        follow: 'task',
        taskId: result.task?.id ?? null,
        message: t('libreworkspace.store.installing', { name: item.label })
      };
    } catch (error) {
      const warning = hardwareWarning(error);
      if (warning && warning.canForce) {
        throw new StoreConfirmError(
          t('libreworkspace.store.noRoom', { name: item.label }),
          t('libreworkspace.store.installAnyway'),
          warning.shortfalls.map((s) => describeShortfall(s, t))
        );
      }
      throw error;
    }
  },

  async uninstall(item) {
    const result = await runAppAction(item.key, 'uninstall');
    return {
      follow: 'task',
      taskId: result.task?.id ?? null,
      message: t('libreworkspace.store.removing', { name: item.label })
    };
  },

  open(item) {
    openApp({ id: item.key, name: item.label, installed: true });
  },

  // Die Aufgabe auf dem Server: Zustand und Protokoll - der Store zeigt daraus
  // Stufe und den Schritt, der gerade läuft (die letzte Zeile).
  async watch(taskId) {
    const task = await getTask(taskId);
    const status =
      task.status === 'completed' ? (task.success && !task.cancelled ? 'done' : 'failed') : task.status;
    return {
      status,
      step: task.cancelled ? t('libreworkspace.ws.store.cancelled') : lastStep(task.log),
      log: task.log,
      stalled: Boolean(task.stalled)
    };
  },

  // Dasselbe App-Fenster wie in der Verwaltung: Rückfrage, Hardware-Warnung,
  // Fortschritt. Ohne Desktop die Seite der App.
  present(item, action) {
    openApp({ id: item.key, name: item.label, installed: action === 'uninstall' });
  },

  async notice() {
    const status = await loadStatus().catch(() => null);
    return status?.tasks && !status.tasks.runs
      ? t('libreworkspace.ws.store.tasksPaused', { reason: status.tasks.reason ?? '' })

      : null;
  },

  async taskFor(item) {
    const { tasks } = await getTasks();
    return tasks.find((t) => t.app_id === item.key && t.status !== 'completed')?.id ?? null;
  }
};
