// Builds the fixture site the e2e tests run against: the pipeline's fixture
// bundle (real values for a small set of languages), a fresh web build, and
// `lae site` to combine them. Nothing here is committed.
import { execFileSync } from "node:child_process";
import { rmSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const web = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const pipeline = path.join(web, "..", "pipeline");
const fixtures = path.join(pipeline, "tests", "fixtures");
const out = path.join(web, "e2e", ".out");

const lae = (...args) =>
  execFileSync("uv", ["run", "--project", pipeline, "lae", ...args], { cwd: pipeline, stdio: "inherit" });
const common = [
  "--mode", "fixture", "--release-id", "test", "--snapshot-date", "2026-12-19",
  "--raw-dir", fixtures, "--manual-dir", fixtures, "--reference-dir", path.join(fixtures, "reference"),
  "--curated-dir", path.join(out, "curated"), "--dist-dir", path.join(out, "dist"),
];

rmSync(out, { recursive: true, force: true });
lae("all", "--skip-fetch", ...common);
execFileSync("yarn", ["-s", "build"], { cwd: web, stdio: "inherit" });
lae("site", ...common, "--web-dist", path.join(web, "dist"), "--out", path.join(out, "site"));
