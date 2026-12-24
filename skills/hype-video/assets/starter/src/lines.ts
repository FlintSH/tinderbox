import raw from "./data/lines.json";

/**
 * Everything that is spoken. Written by audio/lines.py from audio/voice/lines.json and the recordings beside it.
 * `at` is the film frame of the first sound, `frames` the length, `words` the frame each word ends on, counted from `at`.
 * `level` holds one loudness a frame from 0 to 1, for a mouth, a lamp or a meter. `wave` is there if lines.py ran with --wave.
 */
export type Line = { id: string; voice: string; text: string; file: string; at: number; frames: number; words: number[]; level: number[]; wave?: number[][] };
export const lines = raw as unknown as Line[];
export const line = (id: string) => {
  const l = lines.find((x) => x.id === id);
  if (!l) throw new Error(`lines.json has no line "${id}"`);
  return l;
};
