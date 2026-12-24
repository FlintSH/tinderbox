import { AbsoluteFill, useCurrentFrame } from "remotion";
import { color } from "../theme";
import { BAR, BEAT } from "../time";
import { heavy, note } from "./type";

/** Stand-in for a scene that is not built yet. Put one on every scene first and watch the film with its sound: the pacing shows before anything is drawn. */
export const Stub = ({ name, says }: { name: string; says?: string }) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: color.bg, justifyContent: "center", alignItems: "center", gap: 30 }}>
      <div style={{ ...heavy, fontSize: 160, color: color.before }}>{name}</div>
      {says && <div style={{ ...note, fontSize: 44, color: color.soft }}>{says}</div>}
      <div style={note}>{`bar ${Math.floor(f / BAR) + 1}, beat ${Math.floor((f % BAR) / BEAT) + 1}, frame ${f}`}</div>
    </AbsoluteFill>
  );
};
