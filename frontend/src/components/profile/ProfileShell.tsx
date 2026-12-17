"use client";

import { useEffect, type CSSProperties, type ReactNode } from "react";

interface ProfileShellProps {
  darkMode: boolean;
  children: ReactNode;
}

const LIGHT_THEME: Record<string, string> = {
  "--profile-bg": "#F5F7FB",
  "--profile-surface": "#FFFFFF",
  "--profile-surface-soft": "#F7F9FC",
  "--profile-border": "#E5EAF2",
  "--profile-text": "#0B1B3F",
  "--profile-muted": "#64748B",
  "--profile-subtle": "#94A3B8",
  "--profile-input": "#FFFFFF",
};

const DARK_THEME: Record<string, string> = {
  "--profile-bg": "#07111F",
  "--profile-surface": "#0F1C2F",
  "--profile-surface-soft": "#14243A",
  "--profile-border": "rgba(148, 163, 184, 0.18)",
  "--profile-text": "#F1F5F9",
  "--profile-muted": "#A8B6C9",
  "--profile-subtle": "#7C8DA5",
  "--profile-input": "#0B1728",
};

/**
 * Applies the profile theme locally and mirrors it to the document root so
 * shared modals (which may use a portal) inherit the same CSS variables.
 * Global dark styling for Navbar/Sidebar belongs to Agent 1.
 */
export function ProfileShell({ darkMode, children }: ProfileShellProps) {
  const theme = darkMode ? DARK_THEME : LIGHT_THEME;

  useEffect(() => {
    const root = document.documentElement;
    Object.entries(theme).forEach(([key, value]) => {
      root.style.setProperty(key, value);
    });
    root.classList.toggle("dark", darkMode);
    root.dataset.theme = darkMode ? "dark" : "light";
    root.style.colorScheme = darkMode ? "dark" : "light";
    // Leave the other pages in light mode after navigating away.
    return () => {
      root.classList.remove("dark");
      delete root.dataset.theme;
      root.style.colorScheme = "";
    };
  }, [darkMode, theme]);

  return (
    <div
      data-profile-theme={darkMode ? "dark" : "light"}
      style={theme as CSSProperties}
      className="-mx-4 -mt-6 -mb-24 min-h-full pb-24 lg:-mx-8 lg:-mb-8 lg:pb-8 bg-[var(--profile-bg)] text-[var(--profile-text)] transition-colors duration-200"
    >
      {children}
    </div>
  );
}
