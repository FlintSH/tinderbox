import { outExpo, span } from "../ease";

/** Scale of something that lands on a beat: arrives `over` times too large and settles in `frames`. */
export const land = (f: number, on: number, over = 1.16, frames = 9) => (f < on ? 0 : 1 + (over - 1) * (1 - outExpo(span(f, on, on + frames))));

/** 0 before `on`, 1 from `on`. For hard cuts on the beat. */
export const from = (f: number, on: number) => (f >= on ? 1 : 0);

/** Moves a value through stops. Each stop is reached with a fast slam that starts on its frame. */
export const steps = (f: number, start: number, stops: readonly (readonly [frame: number, value: number])[], frames = 7) =>
  stops.reduce((v, [on, to]) => v + (to - v) * outExpo(span(f, on, on + frames)), start);

/**
 * 0 to 1 for a move that has to END on a beat: it speeds up into `to` and stops dead there, with a short spring.
 * An ease-out that ends on the beat feels late, because most of the way is already done before it.
 */
export const slam = (f: number, begin: number, to: number) => (f < to ? span(f, begin, to) ** 2.3 : 1 + 0.012 * Math.exp((to - f) / 2.6) * Math.sin((f - to) * 1.25));
