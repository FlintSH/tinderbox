import { AbsoluteFill, useCurrentFrame } from "remotion";
import { lerp, shake, span } from "../ease";
import { CanvasLayer } from "../kit/CanvasLayer";
import { Flash } from "../kit/Captured";
import type { Rect } from "../kit/layout";
import { land, slam } from "../kit/motion";
import { Hairlines, Selection } from "../kit/Selection";
import { type Block, box, mix, outline, tile, toneOf } from "../kit/tiles";
import { heavy, label, Note, Title } from "../kit/type";
import { n } from "../numbers";
import { color } from "../theme";

/** The part of the last frame that Main captures on the cut. */
export const raceRect: Rect = { x: 100, y: 214, w: 1720, h: 800 };
const LAST = 288, START = 24, LOCK = 72, RESULT = 96, TAKE = [240, 264] as const;

/** Units a frame, the same for both. The new one needs exactly two beats, and that fixes when the old one is done. The race is never eased. */
const RATE = n.download.after / (LOCK - START);
const CELL = 72, TOP = 316;
const before: Block = { x: 140, y: TOP, cell: CELL, rows: 8, units: n.download.before };
const after: Block = { x: 1236, y: TOP, cell: CELL, rows: 4, units: n.download.after };
const DONE = START + n.download.before / RATE;
const loaded = (b: Block, f: number) => Math.min(b.units, Math.max(0, f - START) * RATE);

const draw = (canvas: HTMLCanvasElement, f: number, ratio: number) => {
  const ctx = canvas.getContext("2d")!;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  for (const [b, tones] of [[before, color.beforeTones], [after, color.afterTones]] as const) {
    const units = loaded(b, f);
    for (let i = 0; i < units; i++) {
      // What just arrived is still white, and has its own tone five frames later.
      const age = (Math.max(0, f - START) * RATE - i) / RATE;
      tile(ctx, ratio, b.x + Math.floor(i / b.rows) * b.cell, b.y + (i % b.rows) * b.cell, b.cell, 2, mix("#ffffff", toneOf(tones, i), span(age, 0, 5) ** 0.6), Math.min(1, units - i));
    }
  }
};
const grow = (r: Rect, by: number): Rect => ({ x: r.x - by, y: r.y - by, w: r.w + by * 2 - 2, h: r.h + by * 2 - 2 });

/** SAMPLE, bars 7 to 9. The same speed for both. Watching the old one take its time is the point. */
export const Race = () => {
  const f = useCurrentFrame();
  const s = f >= RESULT + 24 ? { x: 0, y: 0 } : f >= RESULT ? shake(f - RESULT, 13, 5) : shake(f - LOCK, 5, 4);
  const small = grow(box(after), 1), t = slam(f, ...TAKE);
  const sel: Rect = { x: lerp(small.x, raceRect.x, t), y: lerp(small.y, raceRect.y, t), w: lerp(small.w, raceRect.w, t), h: lerp(small.h, raceRect.h, t) };
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <AbsoluteFill style={{ transform: `translate(${s.x}px, ${s.y}px)` }}>
        <Title>First download</Title>
        <div style={{ ...label, position: "absolute", left: 138, top: 242, fontSize: 52, color: color.muted }}>before</div>
        <div style={{ ...label, position: "absolute", left: 1234, top: 242, fontSize: 52, color: color.after }}>after</div>
        <CanvasLayer draw={draw} />
        <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
          {f < DONE && <path d={outline(before)} transform="translate(-1 -1)" fill="none" stroke={color.faint} strokeWidth={2.5} />}
          {f < LOCK && <path d={outline(after)} transform="translate(-1 -1)" fill="none" stroke={color.after} strokeWidth={2.5} />}
        </svg>
        {f >= RESULT && <div style={{ ...heavy, position: "absolute", left: 1224, top: 640, fontSize: 198, letterSpacing: "-0.03em", color: color.after, transform: `scale(${land(f, RESULT, 1.18)})`, transformOrigin: "30% 50%" }}>{n.download.percent}</div>}
        {f >= DONE && (
          <div style={{ ...heavy, position: "absolute", left: 1234, top: 846, fontSize: 64 }}>
            <span style={{ color: color.muted }}>{n.download.beforeText}</span> <span style={{ color: color.faint }}>→</span> {n.download.afterText} {n.download.unit}
          </div>
        )}
        <Note>sample data, one tile is 1 MB, both at the same speed</Note>
        {f >= TAKE[0] - 6 && f < TAKE[1] && <Hairlines x={sel.x} y={sel.y + sel.h} opacity={0.18} />}
        {f >= LOCK && <Selection rect={sel} grab={f >= TAKE[0] - 6 && f < TAKE[1] ? "l" : undefined} />}
      </AbsoluteFill>
      <Flash rect={raceRect} cut={LAST} />
    </AbsoluteFill>
  );
};
