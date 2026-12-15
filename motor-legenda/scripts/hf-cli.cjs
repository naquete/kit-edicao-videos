// Resolve CLI ownership once for matting, transcription, and shell rendering.
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
function hfCli(checkout) {
  // [HB] copia local do motor: usa o launcher do plugin HyperFrames instalado no Claude Code.
  // Ordem: variavel HF_PLUGIN_CLI (a esteira define) > versao mais nova no cache de plugins.
  if (process.env.HF_PLUGIN_CLI && fs.existsSync(process.env.HF_PLUGIN_CLI)) return process.env.HF_PLUGIN_CLI;
  try {
    const base = path.join(os.homedir(), ".claude/plugins/cache/hyperframes/hyperframes");
    const rel = "skills/hyperframes/scripts/plugin-cli.mjs";
    const vs = fs.readdirSync(base).filter((v) => fs.existsSync(path.join(base, v, rel)))
      .sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
    if (vs.length) return path.join(base, vs[vs.length - 1], rel).split(path.sep).join("/");
  } catch {}
  const root = path.resolve(__dirname, "../../..");
  for (const dir of [checkout, process.env.HYPERFRAMES_ROOT].filter(Boolean)) {
    const cli = path.join(dir, "packages/cli/dist/cli.js");
    if (fs.existsSync(cli)) return cli;
  }
  const manifests = [
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    "gemini-extension.json",
  ];
  if (
    !fs.existsSync(path.join(root, "packages/cli/dist/cli.js")) &&
    manifests.some((p) => fs.existsSync(path.join(root, p)))
  ) {
    return path.join(root, "skills/hyperframes/scripts/plugin-cli.mjs");
  }
  for (const dir of [root, path.join(os.homedir(), "Downloads/hyperframes")].filter(Boolean)) {
    const cli = path.join(dir, "packages/cli/dist/cli.js");
    if (fs.existsSync(cli)) return cli;
  }
  throw new Error(
    "HyperFrames CLI unavailable: install the full plugin or set HYPERFRAMES_ROOT to a built checkout.",
  );
}
module.exports = { hfCli };
if (require.main === module) console.log(hfCli(process.argv[2]));
