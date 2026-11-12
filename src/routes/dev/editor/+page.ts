// Nur in der Entwicklung (`npm start`, Browsertests) - im gebauten Paket gibt es die Seite nicht.
import { error } from '@sveltejs/kit';

export function load() {
  if (!import.meta.env.DEV) error(404);
}
