import type { ComponentType } from "react";
import film from "./film.json";
import type { Rect } from "./kit/layout";
import { Board, boardRect } from "./scenes/Board";
import { Clocks, clocksRect } from "./scenes/Clocks";
import { Drop } from "./scenes/Drop";
import { End } from "./scenes/End";
import { Hook } from "./scenes/Hook";
import { Race, raceRect } from "./scenes/Race";
import { Turn } from "./scenes/Turn";
import { at } from "./time";

export const WIDTH = film.width;
export const HEIGHT = film.height;

/**
 * The scenes of film.json with their components. Each one is also its own composition ("scene-<id>"), so a shot can be
 * looked at and rendered alone. A scene's useCurrentFrame() starts at 0 in both places.
 * `capture` marks scenes that end on a shutter: that part of their last frame shrinks away over the next scene.
 */
const shots: Record<string, { component: ComponentType; capture?: Rect }> = {
  hook: { component: Hook },
  turn: { component: Turn },
  drop: { component: Drop },
  race: { component: Race, capture: raceRect },
  clocks: { component: Clocks, capture: clocksRect },
  board: { component: Board, capture: boardRect },
  end: { component: End },
};

export type Scene = { id: string; from: number; frames: number; component: ComponentType; capture?: Rect };
export const scenes: readonly Scene[] = film.scenes.map(({ id, from, to }) => {
  const shot = shots[id];
  if (!shot) throw new Error(`timeline.ts has no component for scene "${id}"`);
  return { id, from: at(from), frames: at(to) - at(from), ...shot };
});
export const DURATION = scenes.reduce((end, s) => Math.max(end, s.from + s.frames), 0);
