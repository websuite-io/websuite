import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/** Meldungen an Konten (Core 1.3.8) - `/api/notifications` (`platform/notifications.py`). */
export interface NotificationItem {
  id: string;
  module: string;
  /** Schlüssel für `t()` aus den Texten des Moduls, mit `params`. */
  key: string;
  params: Record<string, string | number>;
  /** Pfad der App oder leer. */
  href: string;
  created_at: string;
  read: boolean;
}

export interface NotificationList {
  items: NotificationItem[];
  unread: number;
}

export async function loadNotifications(): Promise<NotificationList> {
  const response = await apiFetch('/api/notifications');
  const parsed = await readJson<NotificationList>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function markRead(body: { ids: string[] } | { all: true }): Promise<void> {
  await apiFetch('/api/notifications/read', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(body)
  });
}
