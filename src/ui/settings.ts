export interface UiSettings {
  minimap: boolean;
  moodles: boolean;
  scanlines: boolean;
  reduceMotion: boolean;
}

export const DEFAULT_UI_SETTINGS: UiSettings = {
  minimap: true,
  moodles: true,
  scanlines: true,
  reduceMotion: false,
};

const SETTINGS_KEY = 'fallow_ui_v1';
const LEGACY_SETTINGS_KEY = 'zona_morta_ui_v1';

function isDebug() {
  return location.hash.startsWith('#debug');
}

export function loadUiSettings(): UiSettings {
  if (isDebug()) return { ...DEFAULT_UI_SETTINGS };
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? localStorage.getItem(LEGACY_SETTINGS_KEY) ?? '{}') as Partial<UiSettings>;
    return {
      minimap: typeof saved.minimap === 'boolean' ? saved.minimap : DEFAULT_UI_SETTINGS.minimap,
      moodles: typeof saved.moodles === 'boolean' ? saved.moodles : DEFAULT_UI_SETTINGS.moodles,
      scanlines: typeof saved.scanlines === 'boolean' ? saved.scanlines : DEFAULT_UI_SETTINGS.scanlines,
      reduceMotion: typeof saved.reduceMotion === 'boolean' ? saved.reduceMotion : DEFAULT_UI_SETTINGS.reduceMotion,
    };
  } catch {
    return { ...DEFAULT_UI_SETTINGS };
  }
}

export function saveUiSettings(settings: UiSettings) {
  if (isDebug()) return;
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch {
    // Settings stay until the end of the session.
  }
}

export function applyUiSettings(settings: UiSettings) {
  const root = document.documentElement;
  root.classList.toggle('ui-no-minimap', !settings.minimap);
  root.classList.toggle('ui-no-moodles', !settings.moodles);
  root.classList.toggle('ui-no-scanlines', !settings.scanlines);
  root.classList.toggle('ui-reduce-motion', settings.reduceMotion);
}
