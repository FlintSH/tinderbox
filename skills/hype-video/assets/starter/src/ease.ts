export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
/** 0 to 1 between two frames. */
export const span = (f: number, from: number, to: number) => clamp((f - from) / (to - from));
export const outExpo = (t: number) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t));
export const inExpo = (t: number) => (t <= 0 ? 0 : 2 ** (10 * t - 10));
export const outCubic = (t: number) => 1 - (1 - t) ** 3;
export const inCubic = (t: number) => t ** 3;
export const inOutCubic = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
export const outBack = (t: number, s = 1.7) => 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2;
/** Decaying shake for impacts. `f` is frames since the hit. */
export const shake = (f: number, amp = 10, decay = 9) => (f < 0 ? { x: 0, y: 0 } : { x: amp * Math.exp(-f / decay) * Math.sin(f * 2.4), y: amp * 0.7 * Math.exp(-f / decay) * Math.cos(f * 2.9) });
