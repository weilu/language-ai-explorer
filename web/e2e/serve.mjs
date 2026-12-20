// Serves e2e/.out/site under a Posit-Connect-like subpath so tests prove the
// build works away from the server root.
import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";
import path from "node:path";

export const MOUNT = "/content/test-guid/";
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), ".out", "site");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".md": "text/markdown" };
const port = Number(process.env.PORT ?? 4173);

createServer((req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");
  if (!url.pathname.startsWith(MOUNT)) {
    res.writeHead(404).end("not under mount");
    return;
  }
  const rel = decodeURIComponent(url.pathname.slice(MOUNT.length)) || "index.html";
  const file = path.join(root, rel);
  // Require the separator so a sibling such as "site-private" isn't treated as inside.
  if (file !== root && !file.startsWith(root + path.sep)) {
    res.writeHead(403).end();
    return;
  }
  try {
    if (!statSync(file).isFile()) throw new Error("not a file");
  } catch {
    res.writeHead(404).end();
    return;
  }
  res.writeHead(200, { "content-type": TYPES[path.extname(file)] ?? "application/octet-stream" });
  createReadStream(file).pipe(res);
}).listen(port, () => console.log(`serving ${root} at http://localhost:${port}${MOUNT}`));
