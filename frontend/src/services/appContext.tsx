/**
 * App-wide context — shared city selection and settings
 * so Dashboard city change also updates Alerts & Forecast
 */

import { createContext, useContext, useState, useEffect, type ReactNode } from "react";
import { loadSettings, saveSettings, applyDarkMode } from "./settings";

interface AppContextType {
  selectedCity: string;
  setSelectedCity: (city: string) => void;
  darkMode: boolean;
  toggleDarkMode: () => void;
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

const AppContext = createContext<AppContextType>({
  selectedCity: "visakhapatnam",
  setSelectedCity: () => {},
  darkMode: false,
  toggleDarkMode: () => {},
  activeTab: "overview",
  setActiveTab: () => {},
});

export function AppProvider({ children }: { children: ReactNode }) {
  const settings = loadSettings();
  const [selectedCity, setSelectedCityState] = useState(settings.defaultCity);
  const [darkMode, setDarkMode] = useState(settings.darkMode);
  const [activeTab, setActiveTab] = useState("overview");

  // Apply dark mode on mount
  useEffect(() => {
    applyDarkMode(settings.darkMode);
  }, []);

  function setSelectedCity(city: string) {
    setSelectedCityState(city);
    // Persist as default city
    const s = loadSettings();
    s.defaultCity = city;
    saveSettings(s);
  }

  function toggleDarkMode() {
    const next = !darkMode;
    setDarkMode(next);
    applyDarkMode(next);
    const s = loadSettings();
    s.darkMode = next;
    saveSettings(s);
  }

  return (
    <AppContext.Provider value={{ selectedCity, setSelectedCity, darkMode, toggleDarkMode, activeTab, setActiveTab }}>
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext() {
  return useContext(AppContext);
}
