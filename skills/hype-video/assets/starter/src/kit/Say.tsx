import { useCurrentFrame } from "remotion";
import { line } from "../lines";
import { startOf } from "../time";
import { color } from "../theme";
import { label } from "./type";

/**
 * What a voice says, word by word, each on its first sound. It is set like the label of the tool, so it reads on
 * anything, and it is always in the same place. This is what makes the film work without sound.
 * It stays until `until` (scene frame). `phrases` brings a whole sentence at its first word instead of one word at a time.
 *
 * It is 72 px, and smaller only if the line would not fit: from about 40 letters on. Under 56 nobody can read it on a phone,
 * so make two lines out of anything longer than 50.
 */
export const Say = ({ id, scene, until = Infinity, phrases = false, x = 140, y = 916 }: { id: string; scene: string; until?: number; phrases?: boolean; x?: number; y?: number }) => {
  const f = useCurrentFrame();
  const l = line(id);
  const on = l.at - startOf(scene);
  if (f < on || f >= until) return null;
  const words = l.text.split(" ");
  // A word appears on its first sound, which is where the one before it ends.
  const said = l.words.length === words.length ? words.filter((_, i) => i === 0 || f >= on + l.words[i - 1]!).length : words.length;
  const stop = phrases ? words.findIndex((w, i) => i >= said - 1 && /[.,?!]$/.test(w)) + 1 : said;
  const size = Math.min(72, Math.floor(1588 / (l.text.length * 0.55)));
  return (
    <div style={{ ...label, position: "absolute", left: x, top: y, height: 104, padding: "0 26px", display: "flex", alignItems: "center", whiteSpace: "pre", fontSize: size, color: color.bg, background: "#ffffff" }}>
      {words.slice(0, stop || words.length).join(" ")}
    </div>
  );
};
