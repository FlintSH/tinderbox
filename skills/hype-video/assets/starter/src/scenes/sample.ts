import type { Rect } from "../kit/layout";
import { seeded } from "../kit/random";
import { treemap } from "../kit/tiles";
import type { Cam } from "../kit/camera";
import { n } from "../numbers";

/**
 * SAMPLE. An invented package of n.size.before megabytes: many parts that go, a few that stay.
 * In a real film this is a file with what was measured, one entry for each real part.
 */
const random = seeded(5);
const share = (count: number, steep: number, total: number) => {
  const raw = Array.from({ length: count }, (_, i) => (i + 1) ** -steep * (0.75 + random() * 0.5)).sort((a, b) => b - a);
  const sum = raw.reduce((a, b) => a + b, 0);
  return raw.map((v) => (v / sum) * total);
};
const stays = n.size.after, goes = n.size.before - stays;

/** The whole package hangs on the page here. What goes is on the left, what stays on the right, all in one scale. */
export const MAP: Rect = { x: 140, y: 276, w: 1640, h: 640 };
const cut = MAP.w * (goes / n.size.before);
export const GONE = treemap(share(220, 1.05, goes), { x: 0, y: 0, w: cut, h: MAP.h });
export const KEPT = treemap(share(26, 1.1, stays), { x: cut, y: 0, w: MAP.w - cut, h: MAP.h });
export const TILES = [...GONE, ...KEPT];
/** What stays, on the page. */
export const KEEP: Rect = { x: MAP.x + cut, y: MAP.y, w: MAP.w - cut, h: MAP.h };

/** The camera that shows the map at MAP. */
export const HOME: Cam = { x: 1920 / 2 - MAP.x, y: 1080 / 2 - MAP.y, s: 1 };

/** The performer: one small part of the many that go. */
export const ME = GONE.findIndex((t) => t.w < 46 && t.h > 30 && t.x > cut * 0.7);
