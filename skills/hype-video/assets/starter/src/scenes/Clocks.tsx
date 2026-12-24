import { AbsoluteFill, useCurrentFrame } from "remotion";
import { lerp, shake } from "../ease";
import { Flash } from "../kit/Captured";
import { DW, MX, type Rect } from "../kit/layout";
import { land, slam } from "../kit/motion";
import { Hairlines, Selection } from "../kit/Selection";
import { At, heavy, label, Note, Title } from "../kit/type";
import { n, text } from "../numbers";
import { color } from "../theme";
import { FPS } from "../time";

/** The part of the last frame that Main captures on the cut. */
export const clocksRect: Rect = { x: 100, y: 208, w: 1720, h: 806 };
const LAST = 192, RESULT = 72, TAKE = [160, 176] as const;

/** Measured time in real time: the frame number is the clock. The long bar is as wide as the page allows. */
const PX = DW / n.start.before, THICK = 160;
const ROWS = {
  before: { clock: 234, bar: 360, value: n.start.before, fill: color.before, tone: color.muted, ink: color.soft },
  after: { clock: 588, bar: 714, value: n.start.after, fill: color.after, tone: color.ink, ink: color.bg },
} as const;

const Row = ({ f, row }: { f: number; row: keyof typeof ROWS }) => {
  const { clock, bar, value, fill, tone, ink } = ROWS[row];
  const s = Math.min(f / FPS, value), stopped = Math.ceil(value * FPS);
  return (
    <>
      <div style={{ ...heavy, position: "absolute", left: MX - 4, top: clock, fontSize: 116, letterSpacing: "-0.02em", color: f >= stopped && f < stopped + 5 ? "#ffffff" : tone, transform: `scale(${f >= stopped ? land(f, stopped, 1.08) : 1})`, transformOrigin: "0 70%" }}>
        {text(s, "s")}<span style={{ fontSize: 66, marginLeft: 14 }}>s</span>
      </div>
      <div style={{ position: "absolute", left: MX, top: bar, width: s * PX, height: THICK, background: fill, overflow: "hidden" }}>
        <div style={{ ...label, position: "absolute", left: 28, top: 24, fontSize: 52, color: ink }}>{row}</div>
      </div>
    </>
  );
};

/** SAMPLE, bars 10 and 11. Both start on frame 0 and take exactly as long as the real thing. */
export const Clocks = () => {
  const f = useCurrentFrame();
  const a = Math.ceil(n.start.after * FPS), b = Math.ceil(n.start.before * FPS);
  const s = f >= b ? shake(f - b, 5, 3) : f >= RESULT + 24 ? { x: 0, y: 0 } : f >= RESULT ? shake(f - RESULT, 13, 5) : shake(f - a, 6, 4);
  const done: Rect = { x: MX - 1, y: ROWS.after.bar - 1, w: n.start.after * PX + 2, h: THICK + 2 };
  const t = slam(f, ...TAKE);
  const sel: Rect = { x: lerp(done.x, clocksRect.x, t), y: lerp(done.y, clocksRect.y, t), w: lerp(done.w, clocksRect.w, t), h: lerp(done.h, clocksRect.h, t) };
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <AbsoluteFill style={{ transform: `translate(${s.x}px, ${s.y}px)` }}>
        <Title>Start</Title>
        <At right={MX} y={125} style={{ ...label, fontSize: 60 }}>in real time</At>
        <Row f={f} row="before" />
        <Row f={f} row="after" />
        {f >= RESULT && <div style={{ ...heavy, position: "absolute", left: 640, top: 556, fontSize: 368, letterSpacing: "-0.03em", color: color.after, transform: `scale(${land(f, RESULT, 1.16)})`, transformOrigin: "50% 55%" }}>{n.start.percent}</div>}
        <Note>sample data, start to the first answer</Note>
        {f >= TAKE[0] && f < TAKE[1] && <Hairlines x={sel.x + sel.w} y={sel.y} opacity={0.18} />}
        {f >= a && <Selection rect={sel} grab={f >= TAKE[0] && f < TAKE[1] ? "t" : undefined} />}
      </AbsoluteFill>
      <Flash rect={clocksRect} cut={LAST} />
    </AbsoluteFill>
  );
};
