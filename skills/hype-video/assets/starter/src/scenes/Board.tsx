import type { ComponentType, CSSProperties } from "react";
import { AbsoluteFill, Freeze, useCurrentFrame } from "remotion";
import { lerp, outExpo, span } from "../ease";
import { Flash } from "../kit/Captured";
import { H, W, type Rect } from "../kit/layout";
import { land, slam } from "../kit/motion";
import { Hairlines, Selection } from "../kit/Selection";
import { Smear } from "../kit/Smear";
import { heavy, label, Note } from "../kit/type";
import { n, type Metric } from "../numbers";
import { color } from "../theme";
import { BEAT } from "../time";
import { Clocks } from "./Clocks";
import { Drop } from "./Drop";
import { Race } from "./Race";

/** The finished selection. Main captures it. */
export const boardRect: Rect = { x: 60, y: 34, w: 1800, h: 1012 };
const LAST = 288, TAKE = [238, 258] as const;

/** Left edge and full length of the bars, the names on the left and the right edge of the figures. */
const BX = 630, BW = 480, RIGHT = 1780, LEFT = 140, THICK = 56, THUMB = { w: 320, h: 180 };
const middle = (i: number) => 348 + i * 196;
const barTop = (i: number, after: boolean) => middle(i) + (after ? 7 : -7 - THICK);

/** What comes back in: the shot itself, held on one of its frames and cropped to 16:9. */
type Row = { name: string; m: Metric; scene: ComponentType; frame: number };
const CROP: Rect = { x: 110, y: 76, w: 1700, h: 956 };
const rows: readonly Row[] = [
  { name: "On disk", m: n.size, scene: Drop, frame: 230 },
  { name: "Download", m: n.download, scene: Race, frame: 236 },
  { name: "Start", m: n.start, scene: Clocks, frame: 156 },
];
/** Bars are to scale inside a row: the longer one is always BW. */
const lengths = ({ m }: Row) => ({ before: (m.before / Math.max(m.before, m.after)) * BW, after: (m.after / Math.max(m.before, m.after)) * BW });

/** A shot stops half a beat before its row and opens on the beat. */
const EARLY = BEAT / 2;
const flight = (f: number, stop: number) => lerp(1400, 0, span(f, stop - 9, stop) ** 2.2);
const at = (x: number, y: number, size: number): CSSProperties => ({ position: "absolute", left: x, top: y - size / 2, fontSize: size });

/** One shot of the film comes back, stops, and on the beat it is cropped to the height of the bars and wiped into them. */
const RowView = ({ f, i }: { f: number; i: number }) => {
  const on = BEAT * (i + 1), stop = on - EARLY;
  if (f < stop - 9) return null;
  const row = rows[i]!, { name, m, scene: Shot, frame } = row, l = lengths(row), y = middle(i), x = flight(f, stop);
  const head = outExpo(span(f, on - 1, on + 7)) * BW, fold = outExpo(span(f, on - 4, on + 2));
  const h = lerp(THUMB.h, THICK * 2 + 14, fold), w = lerp(THUMB.w, BW, fold), k = Math.max(w / CROP.w, h / CROP.h);
  return (
    <>
      {f >= on && [false, true].map((after) => (
        <div key={String(after)} style={{ position: "absolute", left: BX, top: barTop(i, after), width: Math.min(after ? l.after : l.before, head), height: THICK, background: after ? color.after : color.before }} />
      ))}
      {f >= on && (
        <>
          <div style={{ ...heavy, ...at(BX + l.before + 22, barTop(i, false) + THICK / 2, 48), fontWeight: 600, letterSpacing: "-0.015em", color: color.muted }}>{m.beforeText} {m.unit}</div>
          <div style={{ ...heavy, ...at(BX + l.after + 22, barTop(i, true) + THICK / 2, 54), fontWeight: 700, letterSpacing: "-0.02em" }}>{m.afterText} {m.unit}</div>
        </>
      )}
      {f < on + 7 && (
        <Smear dx={x - flight(f + 1, stop)} dy={0}>
          <div style={{ position: "absolute", left: BX, top: y - h / 2, width: w, height: h, transform: `translateX(${x}px) scale(${f >= stop ? land(f, stop, 1.05, 6) : 1})`, transformOrigin: "0 50%", clipPath: `inset(-4px -4px -4px ${f >= on ? head : -4}px)` }}>
            <div style={{ position: "absolute", inset: 0, overflow: "hidden", outline: "3px solid #ffffff", background: color.bg }}>
              <div style={{ position: "absolute", width: W, height: H, transformOrigin: "0 0", transform: `translate(${(w - CROP.w * k) / 2 - CROP.x * k}px, ${(h - CROP.h * k) / 2 - CROP.y * k}px) scale(${k})` }}>
                <Freeze frame={frame}><Shot /></Freeze>
              </div>
            </div>
          </div>
        </Smear>
      )}
      {f >= on && (
        <>
          <div style={{ ...label, ...at(LEFT - 1, y, 64) }}>{name}</div>
          <div style={{ ...heavy, position: "absolute", right: W - RIGHT - 5, top: y - 73, fontSize: 146, letterSpacing: "-0.02em", color: color.after, transform: `scale(${land(f, on, 1.09, 8)})`, transformOrigin: "100% 50%" }}>{m.headline}</div>
        </>
      )}
    </>
  );
};

const Key = ({ fill, tone, children }: { fill: string; tone: string; children: string }) => (
  <span style={{ display: "flex", alignItems: "center", gap: 14, color: tone }}>
    <i style={{ width: 36, height: 28, background: fill }} />{children}
  </span>
);

/** Around the last row, where the selection starts. */
const first: Rect = { x: 110, y: middle(rows.length - 1) - 84, w: 1700, h: 168 };

/** SAMPLE, bars 12 to 14. The shots come back, one a beat, and each opens into its row. Then it stands still for two seconds: this is the frame people screenshot. */
export const Board = () => {
  const f = useCurrentFrame(), t = slam(f, ...TAKE);
  const r: Rect = { x: lerp(first.x, boardRect.x, t), y: lerp(first.y, boardRect.y, t), w: lerp(first.w, boardRect.w, t), h: lerp(first.h, boardRect.h, t) };
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <div style={{ ...heavy, position: "absolute", left: 136, top: 84, fontSize: 84 }}>The sample film</div>
      <div style={{ ...label, position: "absolute", right: W - RIGHT, top: 106, display: "flex", gap: 44, fontSize: 44, letterSpacing: "-0.01em" }}>
        <Key fill={color.before} tone={color.muted}>before</Key>
        <Key fill={color.after} tone={color.ink}>after</Key>
      </div>
      {rows.map(({ name }, i) => <RowView key={name} f={f} i={i} />)}
      {f >= BEAT * rows.length && <Note style={{ top: 930 }}>sample data, all of it invented</Note>}
      {f >= TAKE[0] && f < TAKE[1] && <Hairlines x={r.x + r.w / 2} y={r.y} opacity={0.24} />}
      {f >= TAKE[0] && <Selection rect={r} grab={f < TAKE[1] ? "t" : undefined} />}
      <Flash rect={boardRect} cut={LAST} />
    </AbsoluteFill>
  );
};
