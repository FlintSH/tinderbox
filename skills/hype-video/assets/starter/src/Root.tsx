import { Composition, Folder } from "remotion";
import "./fonts";
import { Main } from "./Main";
import { FPS } from "./time";
import { DURATION, HEIGHT, WIDTH, scenes } from "./timeline";

export const Root = () => (
  <>
    <Composition id="Main" component={Main} width={WIDTH} height={HEIGHT} fps={FPS} durationInFrames={DURATION} />
    <Folder name="scenes">
      {scenes.map(({ id, frames, component }) => (
        <Composition key={id} id={`scene-${id}`} component={component} width={WIDTH} height={HEIGHT} fps={FPS} durationInFrames={frames} />
      ))}
    </Folder>
  </>
);
