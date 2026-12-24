import { useCallback } from "react";
import { color } from "../theme";
import type { Cam } from "./camera";
import { CanvasLayer } from "./CanvasLayer";
import { H, W, type Rect } from "./layout";

type Props = {
  tiles: readonly Rect[];
  cam: (frame: number) => Cam;
  /** Colour of a tile. Return null to leave it out. */
  tone: (index: number, frame: number) => string | null;
  /** Positions averaged over the half frame that follows, so what lands on a frame is sharp on it. Use `blurOf` from ./camera. */
  samples?: (frame: number) => number;
};
/** Every position is drawn whole on here and then averaged on the page, so nothing gets darker while it moves. */
const spare = { canvas: null as HTMLCanvasElement | null };

/** Thousands of flat tiles seen by a camera, with real motion blur and a sharp line of one output pixel between them at every size. */
export const TileMap = ({ tiles, cam, tone, samples }: Props) => {
  const draw = useCallback(
    (canvas: HTMLCanvasElement, frame: number, ratio: number) => {
      const page = canvas.getContext("2d")!;
      const n = Math.max(1, Math.round(samples?.(frame) ?? 1));
      page.clearRect(0, 0, canvas.width, canvas.height);
      if (n > 1) {
        spare.canvas ??= document.createElement("canvas");
        if (spare.canvas.width !== canvas.width || spare.canvas.height !== canvas.height) Object.assign(spare.canvas, { width: canvas.width, height: canvas.height });
      }
      const ctx = n > 1 ? spare.canvas!.getContext("2d")! : page;
      for (let k = 0; k < n; k++) {
        const c = cam(n === 1 ? frame : frame + ((k + 0.5) / n) * 0.5);
        const s = c.s * ratio, ox = (W / 2 - c.x * c.s) * ratio, oy = (H / 2 - c.y * c.s) * ratio;
        if (n > 1) {
          ctx.fillStyle = color.bg;
          ctx.fillRect(0, 0, canvas.width, canvas.height);
        }
        tiles.forEach((t, i) => {
          const x = t.x * s + ox, y = t.y * s + oy, w = t.w * s, h = t.h * s;
          if (x > canvas.width || y > canvas.height || x + w < 0 || y + h < 0) return;
          const fill = tone(i, frame);
          if (!fill) return;
          ctx.fillStyle = fill;
          if (w > 5 && h > 5) {
            const a = Math.round(x), b = Math.round(y);
            ctx.fillRect(a, b, Math.round(x + w) - a - ratio, Math.round(y + h) - b - ratio);
          } else ctx.fillRect(x, y, w * 0.86, h * 0.86);
        });
        // A running average: every position ends up with the same weight.
        if (n > 1) {
          page.globalAlpha = 1 / (k + 1);
          page.drawImage(spare.canvas!, 0, 0);
          page.globalAlpha = 1;
        }
      }
    },
    [tiles, cam, tone, samples],
  );
  return <CanvasLayer draw={draw} />;
};
