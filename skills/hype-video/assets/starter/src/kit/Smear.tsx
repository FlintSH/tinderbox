import { useId, type ReactNode } from "react";
import { AbsoluteFill } from "remotion";

/**
 * Motion blur along the page axes for something that moves `dx`, `dy` pixels in this frame. Half a frame of shutter,
 * drawn as the Gaussian with the same spread. Below a few pixels it draws nothing extra, so resting things stay sharp.
 */
export const Smear = ({ dx, dy, children }: { dx: number; dy: number; children: ReactNode }) => {
  const id = useId();
  const sx = Math.abs(dx) * 0.5 * 0.29, sy = Math.abs(dy) * 0.5 * 0.29;
  const on = sx > 1.2 || sy > 1.2;
  return (
    <AbsoluteFill style={{ filter: on ? `url(#${id})` : undefined }}>
      {on && (
        <svg width={0} height={0} style={{ position: "absolute" }}>
          <filter id={id} x="-20%" y="-20%" width="140%" height="140%" colorInterpolationFilters="sRGB"><feGaussianBlur stdDeviation={`${sx} ${sy}`} /></filter>
        </svg>
      )}
      {children}
    </AbsoluteFill>
  );
};
