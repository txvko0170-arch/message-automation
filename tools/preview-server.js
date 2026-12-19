// Static server for previewing the renderer UI in a normal browser.
// Usage: bun run preview   (port 4173 by default, set PORT to change)
const path = require("path");
const fs = require("fs");

const root = path.join(__dirname, "..", "renderer");
const port = Number(process.env.PORT || 4173);
const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png"
};

Bun.serve({
  port,
  hostname: "0.0.0.0",
  fetch(req) {
    const url = new URL(req.url);
    let rel = decodeURIComponent(url.pathname);
    if (rel === "/") rel = "/index.html";
    const file = path.normalize(path.join(root, rel));
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      return new Response("Not found", { status: 404 });
    }
    const body = fs.readFileSync(file);
    return new Response(body, {
      headers: { "content-type": types[path.extname(file)] || "application/octet-stream" }
    });
  }
});

console.log(`Preview server on http://0.0.0.0:${port}`);
