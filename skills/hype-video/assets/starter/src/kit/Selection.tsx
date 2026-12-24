import type { CSSProperties, ReactNode } from "react";
import { font } from "../fonts";
import { color } from "../theme";
import { H, W, type Rect } from "./layout";

const Handle = ({ x, y, c, size }: { x: number; y: number; c: string; size: number }) => (
  <rect x={x - size / 2} y={y - size / 2} width={size} height={size} fill={color.bg} stroke={c} strokeWidth={2.5} />
);

/**
 * A selection: a line, eight handles, and the screen dimmed outside it. `grab` enlarges the handle that is being dragged.
 * This is the gesture of a screenshot tool. If the product has another gesture (a cursor, a slider, a swipe), draw that one
 * and let it do the same job: it points, it measures, it cuts.
 */
export const Selection = ({ rect, stroke = "#ffffff", dim = 0, handles = true, grab, width = 2.5, opacity = 1 }: { rect: Rect; stroke?: string; dim?: number; handles?: boolean; grab?: "r" | "b" | "t" | "l" | "br"; width?: number; opacity?: number }) => {
  const { x, y, w, h } = rect;
  const points: [string, number, number][] = [
    ["tl", x, y], ["t", x + w / 2, y], ["tr", x + w, y], ["l", x, y + h / 2],
    ["r", x + w, y + h / 2], ["bl", x, y + h], ["b", x + w / 2, y + h], ["br", x + w, y + h],
  ];
  return (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0, opacity, overflow: "visible" }}>
      {/* The dimming reaches past the frame, so a shake never uncovers its edge. */}
      {dim > 0 && <path d={`M-60 -60H${W + 60}V${H + 60}H-60Z M${x} ${y}V${y + h}H${x + w}V${y}Z`} fill={color.bg} fillOpacity={dim} />}
      <rect x={x} y={y} width={Math.max(0, w)} height={Math.max(0, h)} fill="none" stroke={stroke} strokeWidth={width} />
      {handles && points.map(([k, hx, hy]) => <Handle key={k} x={hx} y={hy} c={stroke} size={k === grab ? 20 : 12} />)}
    </svg>
  );
};

/** Hairlines through the cursor, the way a capture tool draws them. */
export const Hairlines = ({ x, y, opacity = 0.28 }: { x: number; y: number; opacity?: number }) => (
  <svg width={W} height={H} style={{ position: "absolute", inset: 0, opacity, overflow: "visible" }}>
    <path d={`M-60 ${y}H${W + 60} M${x} -60V${H + 60}`} stroke="#ffffff" strokeWidth={1.25} />
  </svg>
);

/** The size label of a capture tool. Here it carries a measured value. `size` is the type size, the box follows. */
export const Readout = ({ x, y, children, anchor = "left", size = 27, style }: { x: number; y: number; children: ReactNode; anchor?: "left" | "right"; size?: number; style?: CSSProperties }) => (
  <div style={{ position: "absolute", left: anchor === "left" ? x : undefined, right: anchor === "right" ? W - x : undefined, top: y, height: Math.round(size * 1.7), padding: `0 ${Math.round(size * 0.6)}px`, display: "flex", alignItems: "center", background: "#ffffff", color: color.bg, fontFamily: font.mono, fontWeight: 600, fontSize: size, letterSpacing: "-0.02em", fontVariantNumeric: "tabular-nums", whiteSpace: "pre", ...style }}>
    {children}
  </div>
);
