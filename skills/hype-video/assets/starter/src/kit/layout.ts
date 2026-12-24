import film from "../film.json";

export const W = film.width;
export const H = film.height;
/** Left and right margin of every data shot. The data area is 1640 px wide. */
export const MX = 140;
export const DW = W - MX * 2;
export type Rect = { x: number; y: number; w: number; h: number };
