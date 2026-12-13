/**
 * App Settings — persisted in localStorage
 */

export interface AppSettings {
  darkMode: boolean;
  aqiStandard: "india_cpcb" | "us_epa";
  tempUnit: "celsius" | "fahrenheit";
  defaultCity: string;
  autoRefreshInterval: number; // seconds: 60, 120, 300
  autoDetectGPS: boolean;
}

const DEFAULTS: AppSettings = {
  darkMode: false,
  aqiStandard: "india_cpcb",
  tempUnit: "celsius",
  defaultCity: "visakhapatnam",
  autoRefreshInterval: 60,
  autoDetectGPS: false,
};

const KEY = "airsense_settings";

export function loadSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { ...DEFAULTS };
    return { ...DEFAULTS, ...JSON.parse(raw) };
  } catch {
    return { ...DEFAULTS };
  }
}

export function saveSettings(settings: AppSettings): void {
  localStorage.setItem(KEY, JSON.stringify(settings));
}

export function applyDarkMode(dark: boolean): void {
  if (dark) {
    document.documentElement.setAttribute("data-theme", "dark");
  } else {
    document.documentElement.removeAttribute("data-theme");
  }
}
