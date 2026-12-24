import { AbsoluteFill, useCurrentFrame } from "remotion";
import { inOutCubic, span } from "../ease";
import { blurOf, fit, fly, onPage, type Cam } from "../kit/camera";
import { TileMap } from "../kit/TileMap";
import { mix, toneOf } from "../kit/tiles";
import { Say } from "../kit/Say";
import { At, mono, Title, Value } from "../kit/type";
import { n } from "../numbers";
import { color } from "../theme";
import { HOME, ME, TILES } from "./sample";

const WAKE = 12, LEAVE = 24, THERE = 60, BACK = 154, HOMEAGAIN = 168;
/** Close to the performer, with room for its line on the left. */
const NEAR: Cam = fit(TILES[ME]!, { x: 1080, y: 250, w: 620, h: 520 });

/** Flies in slowly. The way back speeds up and stops dead on the beat. */
const camera = (f: number): Cam => (f < BACK ? fly(HOME, NEAR, inOutCubic(span(f, LEAVE, THERE))) : fly(NEAR, HOME, span(f, BACK, HOMEAGAIN) ** 2.3));

const samples = (f: number) => blurOf(camera, f);
/** Everybody else steps back while it speaks. */
const dim = (f: number) => 0.55 * (span(f, WAKE, WAKE + 6) - span(f, BACK, HOMEAGAIN));
const tone = (i: number, f: number) => (i === ME && f >= WAKE ? "#ffffff" : mix(toneOf(color.beforeTones, i), color.bg, dim(f)));

/** SAMPLE, bars 1 and 2. The whole thing, and somebody in it who wakes up. */
export const Hook = () => {
  const f = useCurrentFrame();
  const me = onPage(camera(f), TILES[ME]!);
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      {(f < LEAVE + 4 || f >= HOMEAGAIN) && (
        <>
          <Title>The sample film</Title>
          <At right={140} y={78}><Value size={142} unit={n.size.unit} tone={color.soft} unitTone={color.muted}>{n.size.beforeText}</Value></At>
        </>
      )}
      <TileMap tiles={TILES} cam={camera} tone={tone} samples={samples} />
      {me.w > 300 && <div style={{ ...mono, position: "absolute", left: me.x + 28, top: me.y + 30, fontSize: 30, color: color.bg }}>placeholder.tsx</div>}
      <Say id="hello" scene="hook" until={BACK} />
    </AbsoluteFill>
  );
};
