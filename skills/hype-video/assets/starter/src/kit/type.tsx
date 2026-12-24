import type { CSSProperties, ReactNode } from "react";
import { font } from "../fonts";
import { color } from "../theme";

/** Headlines and results. */
export const heavy: CSSProperties = { fontFamily: font.sans, fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 1, color: color.ink, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" };
/** Names of things. */
export const label: CSSProperties = { fontFamily: font.sans, fontWeight: 700, letterSpacing: "-0.025em", lineHeight: 1, color: color.ink, whiteSpace: "nowrap" };
/** The one small line that says what was measured. Never below 32 px. */
export const note: CSSProperties = { fontFamily: font.sans, fontWeight: 500, letterSpacing: "-0.012em", lineHeight: 1, color: color.muted, whiteSpace: "nowrap", fontSize: 32 };
/** Values inside a chart, file names, everything the machine wrote. */
export const mono: CSSProperties = { fontFamily: font.mono, fontWeight: 600, letterSpacing: "-0.02em", lineHeight: 1, whiteSpace: "pre", fontVariantNumeric: "tabular-nums" };

export const At = ({ x, right, y, children, style }: { x?: number; right?: number; y: number; children: ReactNode; style?: CSSProperties }) => (
  <div style={{ position: "absolute", left: x, right, top: y, ...style }}>{children}</div>
);

/** A result and its unit, set as one word. The unit is smaller and looser: "MB" and "KB" collide at display tracking. */
export const Value = ({ children, unit, size, tone = color.ink, unitTone, style }: { children: ReactNode; unit?: string; size: number; tone?: string; unitTone?: string; style?: CSSProperties }) => (
  <span style={{ ...heavy, fontSize: size, color: tone, ...style }}>
    {children}
    {unit && <span style={{ fontSize: size * 0.46, letterSpacing: "-0.005em", marginLeft: size * 0.12, color: unitTone ?? tone }}>{unit}</span>}
  </span>
);

/** The name of the shot, always in the same place. */
export const Title = ({ children }: { children: ReactNode }) => (
  <At x={140} y={118} style={{ ...label, fontSize: 72 }}>{children}</At>
);
/** What was measured, always in the same place. */
export const Note = ({ children, style }: { children: ReactNode; style?: CSSProperties }) => (
  <At x={140} y={954} style={{ ...note, ...style }}>{children}</At>
);
