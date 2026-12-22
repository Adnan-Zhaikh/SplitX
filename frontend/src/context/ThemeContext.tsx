"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

export const THEME_KEY = "splitx.theme";

/** Runs before first paint so a dark page never flashes white. */
export const THEME_SCRIPT = `try{if(localStorage.getItem("${THEME_KEY}")==="dark")document.documentElement.classList.add("dark")}catch(e){}`;

const ThemeContext = createContext({ darkMode: false, setDarkMode: (_: boolean) => {} });

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [darkMode, setState] = useState(false);

  const apply = useCallback((value: boolean) => {
    setState(value);
    document.documentElement.classList.toggle("dark", value);
  }, []);

  useEffect(() => {
    const read = () => {
      try {
        apply(window.localStorage.getItem(THEME_KEY) === "dark");
      } catch {
        /* storage unavailable: stay light */
      }
    };
    read();
    // Keep other open tabs in step.
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, [apply]);

  const setDarkMode = useCallback(
    (value: boolean) => {
      apply(value);
      try {
        window.localStorage.setItem(THEME_KEY, value ? "dark" : "light");
      } catch {
        /* the choice lasts until reload */
      }
    },
    [apply],
  );

  return <ThemeContext.Provider value={{ darkMode, setDarkMode }}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
