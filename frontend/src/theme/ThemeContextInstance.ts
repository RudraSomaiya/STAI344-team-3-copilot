import { createContext } from 'react';
import type { Theme } from './inkBleed/params';
import type { Point } from './inkBleed/inkTransition';

export interface ThemeContextValue {
  theme: Theme;
  toggleTheme: (origin?: Point) => void;
  setTheme: (nextTheme: Theme, origin?: Point) => void;
  registerCanvas: (canvas: HTMLCanvasElement) => () => void;
  isAnimating: boolean;
}

export const ThemeContext = createContext<ThemeContextValue | null>(null);
