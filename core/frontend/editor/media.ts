/**
 * Wie der Blockeditor an Dateien kommt - vom einbindenden Modul gegeben, damit der Editor keine Ablage kennt.
 * Module nehmen die Ablage des Core (`docs/roadmap/v1-3-11/medien.md`): `coreMedia(ort)`. Ohne `media` bietet das
 * `/`-Menü keine Medienblöcke an.
 */
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface MediaAdapter {
  /** Eine Datei hochladen; heraus kommt ihre Kennung (die das Modul beim Speichern prüft). */
  upload(file: File): Promise<{ id: string }>;
  /** Die Adresse, unter der der Browser die Datei lädt - eine des eigenen Servers. */
  url(id: string): string;
}

/**
 * Die Ablage des Core für einen **Ort** (`learn.lesson:42`): hochladen mit `PUT /api/core-media` (die Datei als
 * Körper, Rechte prüft das Modul des Orts vor dem Lesen), lesen über `/api/core-media/<id>`. Ein Fehler kommt mit
 * der Meldung des Servers (zu groß, kein Recht), der Editor zeigt sie als Toast.
 */
export function coreMedia(place: string): MediaAdapter {
  return {
    async upload(file) {
      const query = new URLSearchParams({ place, name: file.name });
      const response = await apiFetch(`/api/core-media?${query}`, {
        method: 'PUT',
        headers: { 'X-CSRFToken': csrfToken(), 'Content-Type': 'application/octet-stream' },
        body: file
      });
      const data = await readJson<{ id: string }>(response);
      if (!response.ok || !data?.id) throw new Error(failureMessage(response, data));
      return { id: data.id };
    },
    url: (id) => `/api/core-media/${encodeURIComponent(id)}`
  };
}
