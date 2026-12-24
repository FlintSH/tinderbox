import { AbsoluteFill, useCurrentFrame } from "remotion";
import { shake } from "../ease";
import { land } from "../kit/motion";
import { Selection } from "../kit/Selection";
import { TileMap } from "../kit/TileMap";
import { toneOf } from "../kit/tiles";
import { ThreeLayer } from "../kit/ThreeLayer";
import { At, heavy, Note, Title, Value } from "../kit/type";
import { n } from "../numbers";
import { color } from "../theme";
import { createFall, FALLEN } from "./drop/fall";
import { GONE, HOME, KEEP, MAP, TILES } from "./sample";

const TURNS = 96, PERCENT = 120, SIZES = 144;
const HITS = [[0, 26, 7], [TURNS, 14, 4], [PERCENT, 9, 3.5]] as const;
const jolt = (f: number) => HITS.reduce((s, [on, amp, decay]) => {
  const a = f - on < 24 ? shake(f - on, amp, decay) : { x: 0, y: 0 };
  return { x: s.x + a.x, y: s.y + a.y };
}, { x: 0, y: 0 });

const home = () => HOME;
const tone = (i: number, f: number) => (i < GONE.length ? null : f < TURNS ? toneOf(color.beforeTones, i) : f < TURNS + 2 ? "#ffffff" : toneOf(color.afterTones, i));

/** SAMPLE, bars 4 to 6. The one big moment. What goes loses its hold and falls past us, what stays is the new thing, then the number. */
export const Drop = () => {
  const f = useCurrentFrame(), s = jolt(f), after = f >= TURNS;
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <AbsoluteFill style={{ transform: `translate(${s.x}px, ${s.y}px)` }}>
        <Title>The sample film</Title>
        <At right={140} y={78}><Value size={142} unit={n.size.unit} tone={after ? color.after : color.soft} unitTone={after ? color.after : color.muted}>{n.size.afterText}</Value></At>
        <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
          <rect x={MAP.x} y={MAP.y} width={MAP.w} height={MAP.h} fill="none" stroke={color.ghost} strokeWidth={2.5} strokeDasharray="10 10" />
        </svg>
        <TileMap tiles={TILES} cam={home} tone={tone} />
        {f < FALLEN && <ThreeLayer create={createFall} samples={f < 1 ? 1 : 8} />}
        <Selection rect={KEEP} />
        {f >= PERCENT && <div style={{ ...heavy, position: "absolute", left: 172, top: 356, fontSize: 400, letterSpacing: "-0.04em", color: color.after, transform: `scale(${land(f, PERCENT, 1.18)})`, transformOrigin: "40% 50%" }}>{n.size.percent}</div>}
        {f >= SIZES && (
          <div style={{ ...heavy, position: "absolute", left: 190, top: 762, fontSize: 96, transform: `scale(${land(f, SIZES, 1.1)})`, transformOrigin: "0 50%" }}>
            <span style={{ color: color.muted }}>{n.size.beforeText}</span> <span style={{ color: color.faint }}>→</span> {n.size.afterText} {n.size.unit}
          </div>
        )}
        <Note>sample data, invented</Note>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
