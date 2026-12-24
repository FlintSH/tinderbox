import { useLayoutEffect, useRef } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

export type Draw = (canvas: HTMLCanvasElement, frame: number, pixelRatio: number) => void;

/**
 * Full-frame canvas in real output pixels: 1920x1080 at scale 1, 3840x2160 at scale 2.
 * `draw` runs once per frame before the screenshot and must depend only on the frame,
 * because eight browser tabs render frames out of order.
 */
export const CanvasLayer: React.FC<{ draw: Draw; style?: React.CSSProperties }> = ({ draw, style }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const ratio = typeof window === "undefined" ? 1 : window.devicePixelRatio;
  useLayoutEffect(() => {
    if (ref.current) draw(ref.current, frame, ratio);
  }, [draw, frame, ratio]);
  return (
    <AbsoluteFill style={style}>
      <canvas ref={ref} width={Math.round(width * ratio)} height={Math.round(height * ratio)} style={{ width, height }} />
    </AbsoluteFill>
  );
};
