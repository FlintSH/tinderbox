import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

/**
 * All type is local and variable, so a render never needs the network. Swap these for the product's own typefaces if it has any.
 * loadFont() holds the render until each file has loaded.
 */
export const font = { sans: "Inter", mono: "Geist Mono" } as const;

const files = [
  { family: font.sans, file: "Inter-Variable.ttf", weight: "100 900" },
  { family: font.mono, file: "GeistMono-Variable.ttf", weight: "100 900" },
] as const;

export const fontsReady = Promise.all(files.map(({ family, file, weight }) => loadFont({ family, url: staticFile(`fonts/${file}`), weight, format: "truetype" })));
