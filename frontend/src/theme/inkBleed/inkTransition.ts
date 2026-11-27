/**
 * Adapted from ink-bleed-theme-changer (https://github.com/codemure-official/ink-bleed-theme-changer)
 * Copyright (c) 2026 Codemure
 * Licensed under the MIT License.
 */

import gsap from 'gsap';
import { capturePage, layoutKey, renderScale } from './capture';
import { inkParams } from './params';
import { InkRenderer, type InkFrame, type InkSource } from './inkRenderer';
import type { Theme } from './params';

export interface Point {
  x: number;
  y: number;
}

interface Tween {
  time(): number;
  timeScale(scale?: number): number | Tween;
  kill(): void;
}

const EASE = 'power3.out';
const FADE_OUT = 0.15;
const RESIZE_DEBOUNCE_MS = 250;
const CSS_FADE_S = 0.45;

export const SPREAD = { growth: 0.7, cleanupFrom: 0.45, cleanupReach: 0.4, cleanupPow: 2 };

function farthestCorner(p: Point): number {
  const w = window.innerWidth;
  const h = window.innerHeight;
  return Math.hypot(Math.max(p.x, w - p.x), Math.max(p.y, h - p.y));
}

function randomSeed(): InkFrame['seed'] {
  return {
    x: Math.random() * 100,
    y: Math.random() * 100,
    angle: Math.random() * Math.PI * 2,
  };
}

export class InkTransitionController {
  private renderer: InkRenderer | null = null;
  private readonly state = { progress: 0, time: 0 };
  private tween: Tween | null = null;
  private fade: Tween | null = null;
  private frame: Omit<InkFrame, 'progress' | 'radius' | 'time' | 'cleanup'> | null = null;
  private cssFadeTimer = 0;
  private resizeTimer = 0;
  private cleanupListeners: (() => void) | null = null;
  private onThemeApplied: ((theme: Theme) => void) | null = null;
  private isCapturing = false;
  private capturePromise: Promise<void> | null = null;

  init(canvas: HTMLCanvasElement, onThemeApplied: (theme: Theme) => void): void {
    this.onThemeApplied = onThemeApplied;
    this.renderer = InkRenderer.create(canvas);

    if (!this.renderer) {
      document.documentElement.dataset.ink = 'css';
      return;
    }
    document.documentElement.dataset.ink = 'webgl';

    this.renderer.resize(renderScale());
    const unwatch = this.renderer.watchContext(
      () => this.cancel(),
      () => this.scheduleCapture(0),
    );

    const onResize = () => {
      this.renderer?.resize(renderScale());
      if (this.frame) this.draw();
      this.scheduleCapture(RESIZE_DEBOUNCE_MS);
    };

    window.addEventListener('resize', onResize);

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onReducedMotionChange = () => this.scheduleCapture(0);
    reducedMotion.addEventListener('change', onReducedMotionChange);

    // Initial capture immediately once fonts ready or DOM mounted
    const initialTheme: Theme = document.documentElement.classList.contains('dark') ? 'dark' : 'light';
    if (typeof document !== 'undefined' && 'fonts' in document) {
      void document.fonts.ready.then(() => this.scheduleCapture(50, initialTheme));
    } else {
      this.scheduleCapture(100, initialTheme);
    }

    this.cleanupListeners = () => {
      unwatch();
      window.removeEventListener('resize', onResize);
      reducedMotion.removeEventListener('change', onReducedMotionChange);
      window.clearTimeout(this.resizeTimer);
      window.clearTimeout(this.cssFadeTimer);
    };
  }

  get isAnimating(): boolean {
    return this.frame !== null;
  }

  async toggle(currentTheme: Theme, targetTheme: Theme, originPoint?: Point): Promise<void> {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (reducedMotion) {
      // Immediate switch without transition for reduced motion
      this.cancel();
      this.applyThemeDom(targetTheme);
      return;
    }

    const renderer = this.renderer;
    if (!renderer || renderer.isLost) {
      this.cancel();
      this.crossFade(targetTheme);
      return;
    }

    const scale = renderScale();
    const key = layoutKey(scale);

    // If an initial or background capture is in-flight, await it so we don't abort unnecessarily
    if (this.isCapturing && this.capturePromise) {
      await this.capturePromise;
    }

    // If snapshots are missing for either theme, capture target first
    if (!renderer.hasValid(targetTheme, key) || !renderer.hasValid(currentTheme, key)) {
      await this.captureAll(targetTheme);
    }

    const interrupting = this.frame !== null;
    const canAnimate =
      renderer !== null &&
      !renderer.isLost &&
      renderer.hasValid(targetTheme, key) &&
      (interrupting || renderer.hasValid(currentTheme, key));

    if (!canAnimate) {
      this.cancel();
      this.crossFade(targetTheme);
      this.scheduleCapture(0);
      return;
    }

    let from: InkSource = currentTheme;
    if (interrupting) {
      this.tween?.kill();
      this.fade?.kill();
      this.tween = this.fade = null;
      renderer.resize(scale);
      const frozen = this.currentFrame();
      from = frozen && renderer.freeze(frozen) ? 'composite' : currentTheme;
    }

    const center = originPoint ?? { x: window.innerWidth / 2, y: window.innerHeight / 2 };
    const maxDist = farthestCorner(center);
    const frameSeed = randomSeed();

    this.frame = { from, to: targetTheme, center, maxDist, seed: frameSeed };
    this.state.progress = 0;
    this.state.time = 0;

    renderer.resize(scale);
    this.draw();

    gsap.set(renderer.canvas, { opacity: 1 });
    renderer.canvas.classList.add('is-active');

    // Apply the theme to the live DOM beneath the canvas overlay
    this.applyThemeDom(targetTheme);

    const duration = inkParams.duration;
    this.tween = gsap.to(this.state, {
      progress: 1,
      duration,
      ease: EASE,
      onUpdate: () => {
        this.state.time = this.tween?.time() ?? 0;
        this.draw();
      },
      onComplete: () => this.finish(),
    });
    this.tween.timeScale(inkParams.timeScale);
  }

  private applyThemeDom(theme: Theme): void {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
      document.documentElement.dataset.theme = 'dark';
    } else {
      document.documentElement.classList.remove('dark');
      document.documentElement.dataset.theme = 'light';
    }
    this.onThemeApplied?.(theme);
  }

  private currentFrame(): InkFrame | null {
    if (!this.frame) return null;
    const { progress, time } = this.state;
    const { maxDist } = this.frame;
    const linear = Math.min(1, time / inkParams.duration);
    const ramp = Math.max(0, (linear - SPREAD.cleanupFrom) / (1 - SPREAD.cleanupFrom));
    const cleanup =
      ramp ** SPREAD.cleanupPow * maxDist * SPREAD.cleanupReach + Math.max(0, (linear - 0.97) / 0.03) * maxDist;
    return { ...this.frame, progress, time, radius: progress * maxDist * SPREAD.growth, cleanup };
  }

  private draw(): void {
    const frame = this.currentFrame();
    if (this.renderer && frame) this.renderer.draw(frame);
  }

  private finish(): void {
    const canvas = this.renderer?.canvas;
    this.tween = null;
    if (!canvas) {
      this.hide();
      return;
    }
    this.fade = gsap.to(canvas, {
      opacity: 0,
      duration: FADE_OUT,
      ease: 'none',
      onComplete: () => this.hide(),
    });
  }

  private hide(): void {
    this.fade = null;
    this.frame = null;
    this.renderer?.canvas.classList.remove('is-active');
    // Pre-capture new theme snapshots once idle
    this.scheduleCapture(200);
  }

  private cancel(): void {
    if (!this.frame) return;
    this.tween?.kill();
    this.fade?.kill();
    this.tween = null;
    this.hide();
  }

  private crossFade(toTheme: Theme): void {
    const reducedMotion = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion) {
      this.applyThemeDom(toTheme);
      return;
    }
    const root = document.documentElement;
    root.classList.add('theme-fade');
    root.style.setProperty('--theme-fade', `${CSS_FADE_S}s`);
    this.applyThemeDom(toTheme);

    window.clearTimeout(this.cssFadeTimer);
    this.cssFadeTimer = window.setTimeout(() => {
      root.classList.remove('theme-fade');
      this.scheduleCapture(100);
    }, CSS_FADE_S * 1000 + 50);
  }

  private scheduleCapture(delay: number, preferredFirst?: Theme): void {
    window.clearTimeout(this.resizeTimer);
    this.resizeTimer = window.setTimeout(() => void this.captureAll(preferredFirst), delay);
  }

  private async captureAll(preferredFirst?: Theme): Promise<void> {
    const renderer = this.renderer;
    if (!renderer || renderer.isLost || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      return;
    }

    if (this.isCapturing && this.capturePromise) {
      return this.capturePromise;
    }

    this.isCapturing = true;
    this.capturePromise = (async () => {
      try {
        const scale = renderScale();
        const first = preferredFirst ?? (document.documentElement.classList.contains('dark') ? 'dark' : 'light');
        const second: Theme = first === 'dark' ? 'light' : 'dark';

        const firstSnap = await capturePage(first, scale, renderer.maxTextureSize);
        if (firstSnap) renderer.upload(firstSnap);

        const secondSnap = await capturePage(second, scale, renderer.maxTextureSize);
        if (secondSnap) renderer.upload(secondSnap);
      } catch (err) {
        console.warn('captureAll error:', err);
      } finally {
        this.isCapturing = false;
        this.capturePromise = null;
      }
    })();

    return this.capturePromise;
  }

  destroy(): void {
    this.cancel();
    this.cleanupListeners?.();
    this.renderer?.destroy();
    this.renderer = null;
  }
}
