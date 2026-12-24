import { useCurrentFrame } from "remotion";
import { color } from "../theme";
import { mono } from "./type";

/**
 * A line somebody types: one letter every `every` frames from scene frame `from` on, with the block cursor of a terminal behind it.
 * Six frames are a sixteenth of the beat, so ten keys a second, and that is how fast people type. Its sound is one cue:
 * { "f": from, "s": "run", "n": number of letters, "to": from + every * n }. For a few keys that matter, one "key" each.
 *
 * Use it for what really gets typed there. Typing as decoration is one of the things everybody has seen.
 */
export const Typed = ({ text, from, every = 6, x = 140, y, size = 96, tone = color.ink, prompt = "", cursor = true }: { text: string; from: number; every?: number; x?: number; y: number; size?: number; tone?: string; prompt?: string; cursor?: boolean }) => {
  const f = useCurrentFrame();
  const shown = text.slice(0, Math.max(0, Math.floor((f - from) / every) + 1));
  return (
    <div style={{ ...mono, position: "absolute", left: x, top: y, fontSize: size, lineHeight: 1.2, color: tone }}>
      {prompt && <span style={{ color: color.muted }}>{prompt}</span>}
      {shown}
      {cursor && <span style={{ display: "inline-block", width: "0.6em", height: "1.08em", marginLeft: "0.03em", verticalAlign: "-0.22em", background: tone }} />}
    </div>
  );
};
