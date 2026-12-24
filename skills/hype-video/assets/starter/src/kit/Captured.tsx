import type { ComponentType } from "react";
import { AbsoluteFill, Freeze, useCurrentFrame } from "remotion";
import { inExpo, lerp, outExpo, span } from "../ease";
import { H, W, type Rect } from "./layout";

const THUMB = 300;
const EDGE = 60;
/** How white the shutter gets. More than this is unpleasant in a dark room. */
const FLASH = 0.7;

/**
 * The cut. The last frame of the shot that just ended turns white, shrinks into the corner as a
 * thumbnail, sits there for a moment and leaves. The new shot is already running underneath.
 * Starts on the cut and lasts CAPTURE frames.
 */
export const CAPTURE = 40;
export const Captured = ({ shot: Shot, last, rect }: { shot: ComponentType; last: number; rect: Rect }) => {
  const f = useCurrentFrame();
  const shrink = outExpo(span(f, 0, 13));
  const leave = inExpo(span(f, 27, 39));
  const end = THUMB / rect.w;
  const s = lerp(1, end, shrink);
  const x = lerp(rect.x, W - EDGE - rect.w * end, shrink) + leave * (THUMB + EDGE * 2);
  const y = lerp(rect.y, H - EDGE - rect.h * end, shrink);
  const flash = FLASH * (1 - outExpo(span(f, 0, 9)));
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: 0, top: 0, width: rect.w, height: rect.h, transformOrigin: "0 0", transform: `translate(${x}px, ${y}px) scale(${s})`, overflow: "hidden", outline: `${3 / s}px solid #ffffff` }}>
        <div style={{ position: "absolute", left: -rect.x, top: -rect.y, width: W, height: H }}>
          <Freeze frame={last}>
            <Shot />
          </Freeze>
        </div>
        <AbsoluteFill style={{ background: "#ffffff", opacity: flash }} />
      </div>
    </AbsoluteFill>
  );
};

/** The two frames before the cut: the inside of the selection goes white. Put it last in a shot. */
export const Flash = ({ rect, cut }: { rect: Rect; cut: number }) => {
  const f = useCurrentFrame();
  if (f < cut - 2 || f >= cut) return null;
  return <div style={{ position: "absolute", left: rect.x, top: rect.y, width: rect.w, height: rect.h, background: "#ffffff", opacity: f === cut - 1 ? FLASH : FLASH / 2 }} />;
};
