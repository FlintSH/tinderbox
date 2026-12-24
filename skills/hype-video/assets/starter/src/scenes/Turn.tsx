import { AbsoluteFill, useCurrentFrame } from "remotion";
import { inOutCubic, lerp, outCubic, span } from "../ease";
import type { Rect } from "../kit/layout";
import { Say } from "../kit/Say";
import { Hairlines, Selection } from "../kit/Selection";
import { TileMap } from "../kit/TileMap";
import { toneOf } from "../kit/tiles";
import { At, Title, Value } from "../kit/type";
import { n } from "../numbers";
import { color } from "../theme";
import { HOME, KEEP, MAP, ME, TILES } from "./sample";

/** How dark everything outside the selection gets. The first picture of `drop` starts with the same. */
export const DIM = 0.62;
const GRAB = 8, STOP = 30, ON = 52, LOCK = 68;
const NEXT_TO = MAP.x + TILES[ME]!.x - 9;
/** The left edge of the tool: up to the performer, a moment of nothing, then past it. */
const edge = (f: number) => (f < ON ? lerp(MAP.x, NEXT_TO, outCubic(span(f, GRAB, STOP))) : lerp(NEXT_TO, KEEP.x, inOutCubic(span(f, ON, LOCK))));

const home = () => HOME;
const tone = (i: number) => (i === ME ? "#ffffff" : toneOf(color.beforeTones, i));

/** SAMPLE, bar 3. No music. The tool draws its line, and one of them understands. The last 18 frames are still and silent: the drop starts from this picture. */
export const Turn = () => {
  const f = useCurrentFrame();
  const x = edge(f), rect: Rect = { x, y: MAP.y, w: MAP.x + MAP.w - x, h: MAP.h };
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <Title>The sample film</Title>
      <At right={140} y={78}><Value size={142} unit={n.size.unit} tone={color.soft} unitTone={color.muted}>{n.size.beforeText}</Value></At>
      <TileMap tiles={TILES} cam={home} tone={tone} />
      <Selection rect={rect} dim={DIM * span(f, 2, GRAB)} grab={f >= GRAB && f < LOCK ? "l" : undefined} />
      {f < LOCK && <Hairlines x={x} y={MAP.y + MAP.h / 2} opacity={0.2} />}
      <Say id="replace" scene="turn" />
    </AbsoluteFill>
  );
};
