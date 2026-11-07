export type DeviceKind = 'audioinput' | 'videoinput';

const STORAGE_KEYS: Record<DeviceKind, string> = {
  audioinput: 'modulstack:preferredAudioInput',
  videoinput: 'modulstack:preferredVideoInput'
};

/**
 * Die Schlüssel von vor der Umbenennung.
 *
 * Ein localStorage-Schlüssel ist kein Name, sondern eine Adresse: wer ihn
 * ändert, zeigt auf ein leeres Fach. Das Mikrofon, das jemand ausgewählt hatte,
 * wäre damit still vergessen - kein Fehler, keine Meldung, nur plötzlich wieder
 * das falsche Gerät. Deshalb wird der alte Schlüssel beim Lesen weiter befragt
 * und beim nächsten Schreiben von selbst durch den neuen ersetzt.
 */
const LEGACY_KEYS: Record<DeviceKind, string> = {
  audioinput: 'textflow:preferredAudioInput',
  videoinput: 'textflow:preferredVideoInput'
};

function readStored(kind: DeviceKind): string | null {
  try {
    return localStorage.getItem(STORAGE_KEYS[kind]) ?? localStorage.getItem(LEGACY_KEYS[kind]);
  } catch {
    // Private mode / blocked site data.
    return null;
  }
}

function writeStored(kind: DeviceKind, id: string | null): void {
  try {
    if (id) localStorage.setItem(STORAGE_KEYS[kind], id);
    else localStorage.removeItem(STORAGE_KEYS[kind]);
    // Einmal aufräumen: sonst bliebe der alte Schlüssel für immer liegen und
    // würde nach einem `removeItem` oben wieder als Wert durchschlagen.
    localStorage.removeItem(LEGACY_KEYS[kind]);
  } catch {
    /* preference simply will not persist */
  }
}

/**
 * Shared microphone / camera preference, so the audio and video recorders and
 * any future consumer all agree on which device to open. The choice is kept in
 * localStorage (per browser, per device) rather than in the database, because
 * device ids are only meaningful on the machine they were enumerated on.
 */
function createMediaDevicePreferences() {
  let audioInputs = $state<MediaDeviceInfo[]>([]);
  let videoInputs = $state<MediaDeviceInfo[]>([]);
  let audioInputId = $state<string | null>(null);
  let videoInputId = $state<string | null>(null);
  let loaded = $state(false);

  let watching = false;

  const lists: Record<DeviceKind, () => MediaDeviceInfo[]> = {
    audioinput: () => audioInputs,
    videoinput: () => videoInputs
  };

  const canEnumerate = (): boolean =>
    typeof navigator !== 'undefined' &&
    !!navigator.mediaDevices &&
    typeof navigator.mediaDevices.enumerateDevices === 'function';

  const refresh = async (): Promise<void> => {
    if (!canEnumerate()) return;

    if (!loaded) {
      audioInputId = readStored('audioinput');
      videoInputId = readStored('videoinput');
    }

    let devices: MediaDeviceInfo[];
    try {
      devices = await navigator.mediaDevices.enumerateDevices();
    } catch (err) {
      console.error('[mediaDevices] enumerateDevices failed:', err);
      return;
    }

    audioInputs = devices.filter((d) => d.kind === 'audioinput' && d.deviceId);
    videoInputs = devices.filter((d) => d.kind === 'videoinput' && d.deviceId);
    loaded = true;

    // A remembered device that is no longer present must not be requested with
    // `exact`, or getUserMedia fails with OverconstrainedError.
    if (audioInputId && !audioInputs.some((d) => d.deviceId === audioInputId)) {
      select('audioinput', null);
    }
    if (videoInputId && !videoInputs.some((d) => d.deviceId === videoInputId)) {
      select('videoinput', null);
    }
  };

  const select = (kind: DeviceKind, id: string | null): void => {
    const next = id || null;
    if (kind === 'audioinput') audioInputId = next;
    else videoInputId = next;
    writeStored(kind, next);
  };

  const selectedId = (kind: DeviceKind): string | null =>
    kind === 'audioinput' ? audioInputId : videoInputId;

  /**
   * Device labels stay empty until the user has granted access at least once,
   * so the UI needs to explain why the list reads "Mikrofon 1, Mikrofon 2".
   */
  const hasLabels = (kind: DeviceKind): boolean =>
    lists[kind]().some((d) => !!d.label);

  /**
   * Opens the microphone once and closes it again. Before any permission has
   * been granted, browsers report devices with a blank deviceId and no label,
   * so there is nothing to offer the user until this has run.
   */
  const requestAccess = async (kind: DeviceKind = 'audioinput'): Promise<boolean> => {
    if (!canEnumerate()) return false;

    let granted: MediaStream | null = null;
    try {
      granted = await navigator.mediaDevices.getUserMedia(
        kind === 'videoinput' ? { video: true } : { audio: true }
      );
      return true;
    } catch (err) {
      console.error('[mediaDevices] Access request failed:', err);
      return false;
    } finally {
      granted?.getTracks().forEach((track) => track.stop());
      await refresh();
    }
  };

  const startWatching = (): void => {
    if (watching || !canEnumerate() || !navigator.mediaDevices.addEventListener) return;
    watching = true;
    navigator.mediaDevices.addEventListener('devicechange', refresh);
  };

  const stopWatching = (): void => {
    if (!watching) return;
    watching = false;
    navigator.mediaDevices.removeEventListener('devicechange', refresh);
  };

  return {
    get audioInputs() { return audioInputs; },
    get videoInputs() { return videoInputs; },
    get audioInputId() { return audioInputId; },
    get videoInputId() { return videoInputId; },
    get loaded() { return loaded; },
    list: (kind: DeviceKind) => lists[kind](),
    selectedId,
    hasLabels,
    select,
    refresh,
    requestAccess,
    startWatching,
    stopWatching,
    canEnumerate
  };
}

export const mediaDevices = createMediaDevicePreferences();
