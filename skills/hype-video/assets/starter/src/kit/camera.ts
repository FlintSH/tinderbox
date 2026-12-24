import { clamp, lerp } from "../ease";
import { H, W, type Rect } from "./layout";

/** Where we stand over a large flat thing: its point in the middle of the frame, and how large one of its pixels is. */
export type Cam = { x: number; y: number; s: number };

/** Shows the rectangle `r` as large as it gets inside `inside`, a rectangle on the page. */
export const fit = (r: Rect, inside: Rect = { x: 0, y: 0, w: W, h: H }): Cam => {
  const s = Math.min(inside.w / r.w, inside.h / r.h);
  return { s, x: r.x + r.w / 2 - (inside.x + inside.w / 2 - W / 2) / s, y: r.y + r.h / 2 - (inside.y + inside.h / 2 - H / 2) / s };
};

/**
 * Flies between two places. The size changes evenly to the eye, and the point that is right in both views stays still,
 * so a zoom never swims. `t` is already eased. `rise` pulls back in the middle, for long ways.
 */
export const fly = (a: Cam, b: Cam, t: number, rise = 0): Cam => {
  const s = Math.exp(lerp(Math.log(a.s), Math.log(b.s), t)) * (1 - rise * Math.sin(Math.PI * clamp(t)));
  const k = Math.abs(a.s - b.s) < 1e-6 ? t : (1 / s - 1 / a.s) / (1 / b.s - 1 / a.s);
  const u = rise ? t : k;
  return { s, x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u) };
};

/** A rectangle of the thing, on the page. */
export const onPage = (c: Cam, r: Rect): Rect => ({ x: (r.x - c.x) * c.s + W / 2, y: (r.y - c.y) * c.s + H / 2, w: r.w * c.s, h: r.h * c.s });

/** How many positions to average for motion blur: one while the camera stands, more the faster it goes. For `TileMap`. */
export const blurOf = (cam: (f: number) => Cam, f: number, most = 14) => {
  const a = cam(f), b = cam(f + 0.5);
  const speed = Math.hypot(a.x - b.x, a.y - b.y) * b.s + Math.abs(b.s / a.s - 1) * 900;
  return speed < 8 ? 1 : Math.min(most, Math.ceil(speed / 9));
};

/** How far something at a page point moves from this frame to the next, for `Smear`. */
export const drift = (cam: (f: number) => Cam, f: number, x = W / 2, y = H / 2) => {
  const a = cam(f), b = cam(f + 0.5);
  const mx = a.x + (x - W / 2) / a.s, my = a.y + (y - H / 2) / a.s;
  return { dx: 2 * ((mx - b.x) * b.s + W / 2 - x), dy: 2 * ((my - b.y) * b.s + H / 2 - y) };
};
