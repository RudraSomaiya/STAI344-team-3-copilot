import React, { useEffect, useRef } from 'react';
import { useTheme } from './useTheme';

export const InkOverlay: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const { registerCanvas } = useTheme();

  useEffect(() => {
    if (canvasRef.current) {
      const unregister = registerCanvas(canvasRef.current);
      return unregister;
    }
  }, [registerCanvas]);

  return <canvas ref={canvasRef} className="ink-canvas" aria-hidden="true" />;
};
