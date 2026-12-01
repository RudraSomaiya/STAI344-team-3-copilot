/**
 * Adapted from ink-bleed-theme-changer (https://github.com/codemure-official/ink-bleed-theme-changer)
 * Copyright (c) 2026 Codemure
 * Licensed under the MIT License.
 */

import type { Theme } from './params';

export interface Snapshot {
  theme: Theme;
  canvas: HTMLCanvasElement;
  scale: number;
  key: string;
  ms: number;
}

const BACKGROUND: Record<Theme, string> = {
  light: '#fff7fc',
  dark: '#120917',
};

const isCoarsePointer = (): boolean =>
  typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches;

export function renderScale(): number {
  if (typeof window === 'undefined') return 1;
  const cap = isCoarsePointer() ? 1.5 : 2;
  return Math.min(window.devicePixelRatio || 1, cap);
}

export function documentSize(): { width: number; height: number } {
  if (typeof document === 'undefined') return { width: 1200, height: 800 };
  const el = document.documentElement;
  return { width: el.clientWidth, height: Math.max(el.scrollHeight, el.clientHeight) };
}

export function layoutKey(scale: number): string {
  const { width } = documentSize();
  return `${width}@${scale}`;
}

const colorSanitizerCanvas = typeof document !== 'undefined' ? document.createElement('canvas') : null;
if (colorSanitizerCanvas) {
  colorSanitizerCanvas.width = 1;
  colorSanitizerCanvas.height = 1;
}
const colorSanitizerCtx = colorSanitizerCanvas?.getContext('2d', { willReadFrequently: true }) ?? null;

function convertSingleColor(match: string): string {
  try {
    if (colorSanitizerCtx) {
      colorSanitizerCtx.clearRect(0, 0, 1, 1);
      colorSanitizerCtx.fillStyle = match;
      colorSanitizerCtx.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = colorSanitizerCtx.getImageData(0, 0, 1, 1).data;
      return `rgba(${r}, ${g}, ${b}, ${+(a / 255).toFixed(3)})`;
    }
  } catch {
    // fallback
  }
  return 'rgba(0, 0, 0, 0)';
}

export function sanitizeColor(val: string): string {
  if (!val || typeof val !== 'string') return val;
  if (
    !val.includes('oklch') &&
    !val.includes('oklab') &&
    !val.includes('color(') &&
    !val.includes('lab(') &&
    !val.includes('lch(')
  ) {
    return val;
  }
  return val.replace(/(?:oklch|oklab|lab|lch)\([^)]+\)/gi, (m) => convertSingleColor(m));
}

export function wrapWindowComputedStyle(win: Window): () => void {
  const orig = win.getComputedStyle;
  try {
    win.getComputedStyle = function (el: Element, pseudo?: string | null): CSSStyleDeclaration {
      const style = orig.call(this, el, pseudo);
      return new Proxy(style, {
        get(target, prop) {
          if (typeof prop === 'string') {
            if (prop === 'getPropertyValue') {
              return (p: string) => sanitizeColor(target.getPropertyValue(p));
            }
            const val = (target as unknown as Record<string, unknown>)[prop];
            if (typeof val === 'function') {
              return (val as (...args: unknown[]) => unknown).bind(target);
            }
            if (typeof val === 'string') {
              return sanitizeColor(val);
            }
            return val;
          }
          return (target as unknown as Record<string | symbol, unknown>)[prop];
        },
      });
    };
  } catch {
    // If window.getComputedStyle is non-configurable, fallback gracefully
  }
  return () => {
    try {
      win.getComputedStyle = orig;
    } catch {
      // ignore
    }
  };
}

export async function capturePage(theme: Theme, scale: number, maxTextureSize: number): Promise<Snapshot | null> {
  const t0 = performance.now();
  const key = layoutKey(scale);
  const { width, height } = documentSize();

  const safeScale = Math.min(scale, maxTextureSize / width, maxTextureSize / height);

  const restoreMain = typeof window !== 'undefined' ? wrapWindowComputedStyle(window) : () => {};

  try {
    const { default: html2canvas } = await import('html2canvas');
    const canvas = await html2canvas(document.body, {
      scale: safeScale,
      backgroundColor: BACKGROUND[theme],
      x: 0,
      y: 0,
      width,
      height,
      scrollX: 0,
      scrollY: 0,
      windowWidth: width,
      windowHeight: document.documentElement.clientHeight,
      logging: false,
      useCORS: true,
      onclone: (doc: Document) => {
        if (doc.defaultView) {
          wrapWindowComputedStyle(doc.defaultView);
        }
        if (theme === 'dark') {
          doc.documentElement.classList.add('dark');
          doc.documentElement.dataset.theme = 'dark';
        } else {
          doc.documentElement.classList.remove('dark');
          doc.documentElement.dataset.theme = 'light';
        }
        const elements = doc.querySelectorAll('[data-ink-live]');
        for (let i = 0; i < elements.length; i++) {
          const el = elements[i];
          if (el instanceof HTMLElement) {
            el.style.visibility = 'hidden';
          }
        }
      },
    });

    return { theme, canvas, scale: safeScale, key, ms: performance.now() - t0 };
  } catch (err) {
    console.warn('html2canvas capture warning:', err);
    return null;
  } finally {
    restoreMain();
  }
}
