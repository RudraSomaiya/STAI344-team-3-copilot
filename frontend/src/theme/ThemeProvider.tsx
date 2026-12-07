import React, { useEffect, useState, useCallback } from 'react';
import { InkTransitionController, type Point } from './inkBleed/inkTransition';
import type { Theme } from './inkBleed/params';
import { ThemeContext } from './ThemeContextInstance';

const STORAGE_KEY = 'jira_copilot_theme';

function getInitialTheme(): Theme {
  if (typeof window === 'undefined') return 'light';
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === 'dark' || stored === 'light') return stored;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  const [controller] = useState(() => new InkTransitionController());
  const [isAnimating, setIsAnimating] = useState(false);

  useEffect(() => {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
      document.documentElement.dataset.theme = 'dark';
    } else {
      document.documentElement.classList.remove('dark');
      document.documentElement.dataset.theme = 'light';
    }
  }, [theme]);

  const registerCanvas = useCallback(
    (canvas: HTMLCanvasElement) => {
      controller.init(canvas, (appliedTheme) => {
        setTheme(appliedTheme);
        try {
          localStorage.setItem(STORAGE_KEY, appliedTheme);
        } catch (e) {
          console.warn('Unable to persist theme to localStorage', e);
        }
      });

      return () => {
        controller.destroy();
      };
    },
    [controller],
  );

  const applyNextTheme = useCallback(
    (nextTheme: Theme, origin?: Point) => {
      if (nextTheme === theme) return;
      setIsAnimating(true);
      controller.toggle(theme, nextTheme, origin);
      setTimeout(() => {
        setIsAnimating(false);
      }, 1500);
    },
    [theme, controller],
  );

  const toggleTheme = useCallback(
    (origin?: Point) => {
      const nextTheme: Theme = theme === 'dark' ? 'light' : 'dark';
      applyNextTheme(nextTheme, origin);
    },
    [theme, applyNextTheme],
  );

  return (
    <ThemeContext.Provider
      value={{
        theme,
        toggleTheme,
        setTheme: applyNextTheme,
        registerCanvas,
        isAnimating,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
};
