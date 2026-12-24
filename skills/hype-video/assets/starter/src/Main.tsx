import { AbsoluteFill, Sequence } from "remotion";
import { CAPTURE, Captured } from "./kit/Captured";
import { color } from "./theme";
import { scenes } from "./timeline";

export const Main = () => (
  <AbsoluteFill style={{ background: color.bg }}>
    {scenes.map(({ id, from, frames, component: Component }) => (
      <Sequence key={id} name={id} from={from} durationInFrames={frames}>
        <Component />
      </Sequence>
    ))}
    {scenes.map(({ id, from, frames, component, capture }) =>
      capture ? (
        <Sequence key={id} name={`shutter after ${id}`} from={from + frames} durationInFrames={CAPTURE}>
          <Captured shot={component} last={frames - 3} rect={capture} />
        </Sequence>
      ) : null,
    )}
  </AbsoluteFill>
);
