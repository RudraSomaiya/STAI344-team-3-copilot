/**
 * Adapted from ink-bleed-theme-changer (https://github.com/codemure-official/ink-bleed-theme-changer)
 * Copyright (c) 2026 Codemure
 * Licensed under the MIT License.
 */

export type Theme = 'light' | 'dark';

export interface InkParams {
  duration: number;
  tendril: number;
  noiseScale: number;
  softness: number;
  drift: number;
  timeScale: number;
}

export const inkParams: InkParams = {
  duration: 1.1,
  tendril: 0.9,
  noiseScale: 1.0,
  softness: 1.4,
  drift: 1.0,
  timeScale: 1.0,
};

/** Pigment rim color pooled at the frontier, matching the Jira Copilot theme palette */
export const RIM_COLOR: Record<Theme, [number, number, number]> = {
  // Dark mode revealing: aubergine/plum tint
  dark: [0.07, 0.035, 0.09],
  // Light mode revealing: alabaster plum tint
  light: [0.99, 0.97, 0.99],
};
