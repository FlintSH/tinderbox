import { clamp } from "../ease";
import type { Rect } from "./layout";
import { seeded } from "./random";

/** Two honest ways to draw an amount: unit tiles (one square is one unit) and a treemap (area is the amount). */

/** One square is one unit. A block is `rows` tall and fills column by column. The last tile may be a part of one. */
export type Block = { x: number; y: number; cell: number; rows: number; units: number };
export const columns = (b: Block) => Math.ceil(b.units / b.rows);
export const box = (b: Block): Rect => ({ x: b.x, y: b.y, w: columns(b) * b.cell, h: b.rows * b.cell });

/** The outline of a block. The last column is as tall as what is in it, so the empty outline already has the true size. */
export const outline = (b: Block) => {
  const { x, y, w, h } = box(b);
  const rest = b.units - (columns(b) - 1) * b.rows;
  return `M${x} ${y}H${x + w}V${y + rest * b.cell}H${x + w - b.cell}V${y + h}H${x}Z`;
};

/** Which of the neighbouring tones a tile has. Always the same one for the same tile. */
const pick = Array.from({ length: 400 }, (_, i) => Math.floor(seeded(i * 7919 + 11)() * 4));
export const toneOf = (tones: readonly string[], i: number) => tones[pick[i % 400]! % tones.length]!;

const channels = (hex: string) => [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16));
/** Between two flat colours. */
export const mix = (a: string, b: string, t: number) => {
  const p = channels(a), q = channels(b);
  return `rgb(${p.map((v, k) => Math.round(v + (q[k]! - v) * clamp(t))).join(",")})`;
};

/** One tile on the pixel grid with a sharp line of `gap` page pixels to its neighbours. `part` fills it from the top. */
export const tile = (ctx: CanvasRenderingContext2D, ratio: number, x: number, y: number, cell: number, gap: number, fill: string, part = 1) => {
  const a = Math.round(x * ratio), b = Math.round(y * ratio);
  const w = Math.round((x + cell) * ratio) - a, h = Math.round((y + cell) * ratio) - b;
  ctx.fillStyle = fill;
  ctx.fillRect(a, b, w - gap * ratio, (h - gap * ratio) * part);
};

/** Squarified treemap. Every area is its value to scale, in the order of `values` (sort them, largest first, for good shapes). */
export const treemap = (values: readonly number[], inside: Rect): Rect[] => {
  const total = values.reduce((a, b) => a + b, 0), k = (inside.w * inside.h) / total;
  const out: Rect[] = [];
  let { x, y, w, h } = inside;
  let i = 0;
  while (i < values.length) {
    const side = Math.min(w, h);
    const worst = (sum: number, big: number, small: number) => Math.max((side * side * big) / (sum * sum), (sum * sum) / (side * side * small));
    let sum = values[i]! * k, big = sum, small = sum, end = i + 1;
    while (end < values.length) {
      const a = values[end]! * k, nextSum = sum + a, nextBig = Math.max(big, a), nextSmall = Math.min(small, a);
      if (worst(nextSum, nextBig, nextSmall) > worst(sum, big, small)) break;
      [sum, big, small] = [nextSum, nextBig, nextSmall];
      end++;
    }
    const thick = sum / side;
    let along = 0;
    for (; i < end; i++) {
      const len = (values[i]! * k) / thick;
      out.push(w >= h ? { x, y: y + along, w: thick, h: len } : { x: x + along, y, w: len, h: thick });
      along += len;
    }
    if (w >= h) [x, w] = [x + thick, w - thick];
    else [y, h] = [y + thick, h - thick];
  }
  return out;
};
