import film from "./film.json";

/**
 * The clock. film.json holds the tempo and the bar on which each scene starts. The picture, the sound tools and the
 * checks all read it from there, so moving a scene moves its sound with it.
 */
export const FPS = film.fps;
export const BEAT = (60 * FPS) / film.bpm;
export const BAR = BEAT * 4;
if (!Number.isInteger(BEAT / 4)) throw new Error(`At ${film.bpm} BPM and ${FPS} fps a sixteenth is ${BEAT / 4} frames. It has to be whole: 75, 90, 100, 112.5, 150 or 180 BPM at 60 fps.`);

/** Film frame of a musical position. Bars, beats and sixteenths count from 1: at(4, 3) is the third beat of bar 4. */
export const at = (bar: number, beat = 1, sixteenth = 1) => Math.round((bar - 1) * BAR + (beat - 1) * BEAT + ((sixteenth - 1) * BEAT) / 4);

/** Film frame on which a scene starts. */
export const startOf = (id: string) => {
  const scene = film.scenes.find((s) => s.id === id);
  if (!scene) throw new Error(`film.json has no scene "${id}"`);
  return at(scene.from);
};
