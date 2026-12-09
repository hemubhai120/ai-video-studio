#!/usr/bin/env node
/**
 * Render a HyperFrames template (templates/hyperframes/<name>) to MP4.
 *
 * Copies the template into output/.hf/<name>-<format>/, fills the size and
 * duration placeholders, vendors GSAP + Noto fonts (so renders work offline and
 * deterministically), copies any background image into the build, then runs
 * `hyperframes lint` and `hyperframes render --variables-file`.
 *
 * Usage:
 *   node scripts/hf_render.mjs <template> -o out.mp4 [--format youtube|shorts|square]
 *        [--duration 6] [--vars vars.json] [--set key=value ...] [--quality draft|looks|delivery]
 *        [--snapshot 1,3,5]   (PNG frames instead of / before a render)
 *   node scripts/hf_render.mjs --list
 *
 * Examples:
 *   node scripts/hf_render.mjs title-card -o output/title.mp4 \
 *     --set title="కురుక్షేత్రం" --set subtitle="Mahabharata · Episode 12" \
 *     --set background=assets/images/battle.png --duration 6
 *   node scripts/hf_render.mjs shloka-card --format shorts --duration 12 --vars projects/gita/shloka.json -o output/shloka.mp4
 */
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { basename, dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const TEMPLATES = join(ROOT, "templates", "hyperframes");
const FORMATS = {
  youtube: [1920, 1080, "landscape"], landscape: [1920, 1080, "landscape"], "16:9": [1920, 1080, "landscape"],
  shorts: [1080, 1920, "portrait"], portrait: [1080, 1920, "portrait"], "9:16": [1080, 1920, "portrait"],
  square: [1080, 1080, "square"],
};
const FONT_FILES = ["NotoSans-Bold.ttf", "NotoSans-Regular.ttf", "NotoSerif-Bold.ttf", "NotoSansTelugu-Bold.ttf",
  "NotoSansTelugu-Regular.ttf", "NotoSerifTelugu-Bold.ttf", "NotoSerifTelugu-Regular.ttf",
  "NotoSansDevanagari-Bold.ttf", "NotoSerifDevanagari-Bold.ttf"];

function parseArgs(argv) {
  const a = { set: {}, format: "youtube", duration: 6, quality: "delivery" };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    const next = () => argv[++i];
    if (k === "-o" || k === "--output") a.output = next();
    else if (k === "--format") a.format = next();
    else if (k === "--duration") a.duration = Number(next());
    else if (k === "--vars") a.vars = next();
    else if (k === "--quality") a.quality = next();
    else if (k === "--snapshot") a.snapshot = next();
    else if (k === "--list") a.list = true;
    else if (k === "--set") {
      const kv = next();
      const eq = kv.indexOf("=");
      a.set[kv.slice(0, eq)] = kv.slice(eq + 1);
    } else if (!a.template) a.template = k;
    else throw new Error(`unknown argument: ${k}`);
  }
  return a;
}

function sh(cmd, args, opts = {}) {
  console.error(`[hf] $ ${cmd} ${args.join(" ")}`);
  const r = spawnSync(cmd, args, { stdio: "inherit", ...opts });
  if (r.status !== 0) throw new Error(`${cmd} exited with ${r.status}`);
}

export function buildProject(template, { format = "youtube", duration = 6, vars = {} } = {}) {
  const src = join(TEMPLATES, template);
  if (!existsSync(join(src, "index.html"))) throw new Error(`no template '${template}' in ${TEMPLATES}`);
  const fmt = FORMATS[format];
  if (!fmt) throw new Error(`unknown format ${format}`);
  const [w, h, res] = fmt;
  const build = join(ROOT, "output", ".hf", `${template}-${format}`);
  rmSync(build, { recursive: true, force: true });
  mkdirSync(join(build, "fonts"), { recursive: true });
  mkdirSync(join(build, "assets"), { recursive: true });
  cpSync(src, build, { recursive: true });
  // Placeholders the variables mechanism cannot express (canvas size / duration).
  const html = readFileSync(join(build, "index.html"), "utf8")
    .replaceAll("__W__", String(w)).replaceAll("__H__", String(h))
    .replaceAll("__RESOLUTION__", res).replaceAll("__DURATION__", String(duration));
  writeFileSync(join(build, "index.html"), html);
  cpSync(join(ROOT, "node_modules", "gsap", "dist", "gsap.min.js"), join(build, "gsap.min.js"));
  for (const f of FONT_FILES) {
    const p = join(ROOT, "assets", "fonts", f);
    if (existsSync(p)) cpSync(p, join(build, "fonts", f));
  }
  // Media referenced by variables must live inside the project folder.
  const out = { ...vars };
  for (const [k, v] of Object.entries(out)) {
    if (typeof v !== "string" || !/\.(png|jpe?g|webp|gif|svg|mp4|webm|mov|mp3|wav|m4a)$/i.test(v)) continue;
    const abs = resolve(ROOT, v);
    if (!existsSync(abs)) throw new Error(`${k}: file not found ${v}`);
    const dest = `assets/${k}${extname(abs).toLowerCase()}`;
    cpSync(abs, join(build, dest));
    out[k] = dest;
  }
  writeFileSync(join(build, "variables.json"), JSON.stringify(out, null, 2));
  writeFileSync(join(build, "meta.json"), JSON.stringify({ id: `${template}-${format}`, name: template }, null, 2));
  return build;
}

const HF = join(ROOT, "node_modules", ".bin", "hyperframes");

/** Prefer chrome-headless-shell: it supports HeadlessExperimental.beginFrame, so
 * HyperFrames captures frames deterministically instead of falling back to
 * screenshot mode. Respects an explicit HYPERFRAMES_BROWSER_PATH. */
function browserEnv() {
  if (process.env.HYPERFRAMES_BROWSER_PATH) return {};
  const roots = [process.env.PLAYWRIGHT_BROWSERS_PATH, "/opt/pw-browsers",
    join(process.env.HOME || "", ".cache", "ms-playwright")].filter(Boolean);
  for (const r of roots) {
    if (!existsSync(r)) continue;
    for (const d of readdirSync(r).filter((x) => x.startsWith("chromium_headless_shell")).sort().reverse()) {
      for (const sub of readdirSync(join(r, d))) {
        const exe = join(r, d, sub, "chrome-headless-shell");
        if (existsSync(exe)) return { HYPERFRAMES_BROWSER_PATH: exe, PUPPETEER_EXECUTABLE_PATH: exe };
      }
    }
  }
  return {};
}

export function render(build, output, quality = "delivery") {
  sh(HF, ["lint", "."], { cwd: build });
  const benv = browserEnv();
  console.error(`[hf] browser: ${benv.HYPERFRAMES_BROWSER_PATH || process.env.HYPERFRAMES_BROWSER_PATH || "hyperframes default (CHROME_PATH / bundled)"}`);
  const outAbs = resolve(ROOT, output);
  mkdirSync(dirname(outAbs), { recursive: true });
  sh(HF, ["render", "-o", outAbs, "--fps", "30", "--quality", quality, "--variables-file", "variables.json", "--quiet"],
    { cwd: build, env: { ...process.env, ...benv, HYPERFRAMES_SKIP_SKILLS: "1" } });
  return outAbs;
}

function main() {
  const a = parseArgs(process.argv.slice(2));
  if (a.list || !a.template) {
    console.log(readdirSync(TEMPLATES).filter((d) => existsSync(join(TEMPLATES, d, "index.html"))).join("\n"));
    return;
  }
  const vars = { ...(a.vars ? JSON.parse(readFileSync(a.vars, "utf8")) : {}), ...a.set };
  const build = buildProject(a.template, { format: a.format, duration: a.duration, vars });
  if (a.snapshot) {
    sh(HF, ["snapshot", "--at", a.snapshot], { cwd: build, env: { ...process.env, ...browserEnv() } });
  }
  if (a.output) console.log(render(build, a.output, a.quality));
  else if (!a.snapshot) console.error(`[hf] built ${build} (pass -o out.mp4 to render)`);
}

if (process.argv[1] && basename(process.argv[1]) === basename(fileURLToPath(import.meta.url))) {
  try { main(); } catch (e) { console.error(`[hf] ERROR: ${e.message}`); process.exit(1); }
}
