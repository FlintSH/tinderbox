import { AbsoluteFill, useCurrentFrame } from "remotion";
import { span } from "../ease";
import { land } from "../kit/motion";
import { Say } from "../kit/Say";
import { heavy, label, mono } from "../kit/type";
import { color } from "../theme";

const WHERE = 24, DARK = 96, WAKES = 104;

/** SAMPLE, bars 15 and 16. The last hit rings out over the name and where to get it. Then it goes dark, and one last thing pays off the opening. */
export const End = () => {
  const f = useCurrentFrame();
  if (f >= DARK)
    return (
      <AbsoluteFill style={{ background: "#000000" }}>
        {f >= WAKES && <div style={{ position: "absolute", left: 1250, top: 330, width: 280, height: 280, background: "#ffffff" }}><div style={{ ...mono, position: "absolute", left: 18, top: 20, fontSize: 24, color: "#000000" }}>placeholder.tsx</div></div>}
        <Say id="still" scene="end" />
      </AbsoluteFill>
    );
  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <div style={{ ...heavy, position: "absolute", left: 0, width: 1920, textAlign: "center", top: 330, fontSize: 252, letterSpacing: "-0.04em", transform: `scale(${land(f, 0, 1.1)})` }}>Name</div>
      <div style={{ ...label, fontWeight: 600, position: "absolute", left: 0, width: 1920, textAlign: "center", top: 668, fontSize: 60, letterSpacing: "-0.015em", color: color.muted, opacity: span(f, WHERE - 1, WHERE + 5) }}>where to get it</div>
    </AbsoluteFill>
  );
};
