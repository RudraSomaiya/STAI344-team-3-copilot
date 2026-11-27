declare module 'html2canvas' {
  interface Html2CanvasOptions {
    scale?: number;
    backgroundColor?: string | null;
    x?: number;
    y?: number;
    width?: number;
    height?: number;
    scrollX?: number;
    scrollY?: number;
    windowWidth?: number;
    windowHeight?: number;
    logging?: boolean;
    useCORS?: boolean;
    onclone?: (doc: Document) => void;
  }

  const html2canvas: (
    element: HTMLElement,
    options?: Html2CanvasOptions
  ) => Promise<HTMLCanvasElement>;

  export default html2canvas;
}

declare module 'gsap' {
  interface TweenOptions {
    progress?: number;
    opacity?: number;
    duration?: number;
    ease?: string;
    onUpdate?: () => void;
    onComplete?: () => void;
  }

  interface Tween {
    time(): number;
    timeScale(scale?: number): number | Tween;
    kill(): void;
  }

  interface GsapStatic {
    to(target: unknown, vars: TweenOptions): Tween;
    set(target: unknown, vars: Record<string, unknown>): void;
  }

  const gsap: GsapStatic;
  export default gsap;
}
