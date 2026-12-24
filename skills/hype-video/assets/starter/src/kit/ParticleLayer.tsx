import { useMemo } from "react";
import { CanvasLayer, type Draw } from "./CanvasLayer";
import { seeded } from "./random";

/** Writes x and y in composition pixels for particle `i` at a fractional frame. */
export type Path = (i: number, frame: number, out: Float32Array) => void;

type Buffers = { light: Float32Array; image: ImageData };
const NOISE_SIZE = 65536;
const ROW = 4096;
const NOISE = (() => {
  const r = seeded(7);
  return Float32Array.from({ length: NOISE_SIZE + ROW }, () => r() + r() - 1);
})();

/**
 * Additive particles, summed in floating point, tone mapped once and dithered to 8 bits.
 * `steps` spreads each particle over half a frame of movement (a 180 degree shutter).
 * The buffer covers the whole frame and is opaque, so this is the bottom layer.
 */
export const ParticleLayer: React.FC<{
  count: number;
  path: Path;
  steps?: number;
  /** Light per particle. The result rolls off, it never clips. */
  energy?: number;
  background?: readonly [number, number, number];
  tint?: readonly [number, number, number];
}> = ({ count, path, steps = 6, energy = 3.2, background = [9, 11, 15], tint = [249, 115, 22] }) => {
  const draw = useMemo<Draw>(() => {
    let buffers: Buffers | null = null;
    const p = new Float32Array(2);
    return (canvas, frame, ratio) => {
      const { width: w, height: h } = canvas;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("No 2D canvas");
      if (!buffers || buffers.image.width !== w) {
        const image = ctx.createImageData(w, h);
        for (let i = 3; i < image.data.length; i += 4) image.data[i] = 255;
        buffers = { light: new Float32Array(w * h), image };
      }
      const { light, image } = buffers;
      light.fill(0);
      const e = (energy * ratio * ratio) / steps;
      for (let s = 0; s < steps; s++) {
        const at = frame + (s / steps) * 0.5;
        for (let i = 0; i < count; i++) {
          path(i, at, p);
          const x = p[0]! * ratio;
          const y = p[1]! * ratio;
          const xi = Math.floor(x);
          const yi = Math.floor(y);
          if (xi < 0 || yi < 0 || xi >= w - 1 || yi >= h - 1) continue;
          const fx = x - xi;
          const fy = y - yi;
          const o = yi * w + xi;
          light[o]! += e * (1 - fx) * (1 - fy);
          light[o + 1]! += e * fx * (1 - fy);
          light[o + w]! += e * (1 - fx) * fy;
          light[o + w + 1]! += e * fx * fy;
        }
      }
      const d = image.data;
      const row = seeded(frame + 1);
      const [br, bg, bb] = background;
      const [tr, tg, tb] = tint;
      for (let y = 0, o = 0, q = 0; y < h; y++) {
        const start = (row() * NOISE_SIZE) | 0;
        for (let x = 0; x < w; x++, o++, q += 4) {
          const v = light[o]!;
          const k = v === 0 ? 0 : 1 - Math.exp(-v);
          const hot = k * k * 60;
          const n = NOISE[start + (x & (ROW - 1))]!;
          d[q] = br + (tr - br) * k + hot + n;
          d[q + 1] = bg + (tg - bg) * k + hot + n;
          d[q + 2] = bb + (tb - bb) * k + hot + n;
        }
      }
      ctx.putImageData(image, 0, 0);
    };
  }, [count, path, steps, energy, background, tint]);
  return <CanvasLayer draw={draw} />;
};
