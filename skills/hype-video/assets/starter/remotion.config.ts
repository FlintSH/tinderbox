import { Config } from "@remotion/cli/config";

// PNG frames and bt709 keep flat dark areas flat and the colours right. JPEG frames band in the dark.
Config.setRspack(true);
Config.setOverwriteOutput(true);
Config.setVideoImageFormat("png");
Config.setColorSpace("bt709");
Config.setDefaultPremountInSeconds(1);
