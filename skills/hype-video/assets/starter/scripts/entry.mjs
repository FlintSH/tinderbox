#!/usr/bin/env node
// entry.mjs <scene>   writes build/entries/<scene>.tsx, a Remotion entry with only that scene, and prints its path.
// A preview that bundles one scene is quick, and nobody else's unfinished file can break it.
import fs from "node:fs";
import path from "node:path";

export const root = path.resolve(import.meta.dirname, "..");
export const film = JSON.parse(fs.readFileSync(path.join(root, "src/film.json"), "utf8"));
export const entryFor = (id) => {
  const scene = film.scenes.find((s) => s.id === id);
  if (!scene) return null;
  const bar = (4 * 60 * film.fps) / film.bpm;
  const code = `import { Composition, registerRoot } from "remotion";
import "../../src/fonts";
import { ${scene.file} } from "../../src/scenes/${scene.file}";

registerRoot(() => <Composition id="scene-${id}" component={${scene.file}} width={${film.width}} height={${film.height}} fps={${film.fps}} durationInFrames={${Math.round((scene.to - scene.from) * bar)}} />);
`;
  const file = path.join(root, "build/entries", `${id}.tsx`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  if (!fs.existsSync(file) || fs.readFileSync(file, "utf8") !== code) fs.writeFileSync(file, code);
  return file;
};
if (process.argv[1] === import.meta.filename) {
  const file = entryFor(process.argv[2]);
  if (!file) {
    console.error(`film.json has no scene "${process.argv[2]}"`);
    process.exit(1);
  }
  console.log(file);
}
