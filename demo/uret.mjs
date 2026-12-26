// Videoyu üretir: node uret.mjs  (önce uygulama açıkken: node ekran.mjs, python muzik.py)
import {execFileSync} from "node:child_process";
import ffmpeg from "ffmpeg-static";
import ffprobe from "ffprobe-static";
const env = {...process.env, HYPERFRAMES_FFMPEG_PATH: ffmpeg, HYPERFRAMES_FFPROBE_PATH: ffprobe.path, HYPERFRAMES_NO_TELEMETRY: "1", DO_NOT_TRACK: "1"};
execFileSync(process.execPath, ["node_modules/hyperframes/bin/hyperframes.mjs", ...(process.argv.length > 2 ? process.argv.slice(2) : ["render", "--output", "demo.mp4", "--quality", "delivery"])], {stdio: "inherit", env});
