// Static server for previewing the renderer UI in a normal browser.
// Usage: bun run preview   (port 4173 by default, set PORT to change)
//
// Extra test route: /screen/vnc.html shows the real app screen (noVNC) when the
// Linux test session is running (see tools/run-linux-headless.sh).
const path = require("path");
const fs = require("fs");
const net = require("net");

const root = path.join(__dirname, "..", "renderer");
const novncRoot = process.env.NOVNC_DIR || "/tmp/novnc";
const vncPort = Number(process.env.VNC_PORT || 5900);
const port = Number(process.env.PORT || 4173);
const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".map": "application/json",
  ".woff2": "font/woff2"
};

function sendFile(baseDir, rel) {
  const file = path.normalize(path.join(baseDir, rel));
  if (!file.startsWith(baseDir) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    return new Response("Not found", { status: 404 });
  }
  const body = fs.readFileSync(file);
  return new Response(body, {
    headers: {
      "content-type": types[path.extname(file).toLowerCase()] || "application/octet-stream",
      "cache-control": "no-store"
    }
  });
}

let nextClientId = 1;

const server = Bun.serve({
  port,
  hostname: "0.0.0.0",
  fetch(req, srv) {
    const url = new URL(req.url);

    if (url.pathname === "/screen/ws") {
      if (srv.upgrade(req, { data: { id: nextClientId++, tcp: null, queue: [] } })) return undefined;
      return new Response("upgrade failed", { status: 400 });
    }

    if (url.pathname === "/screen" || url.pathname === "/screen/") {
      return Response.redirect("/screen/vnc.html?autoconnect=true&resize=scale&path=screen/ws", 302);
    }

    if (url.pathname.startsWith("/screen/")) {
      if (!fs.existsSync(novncRoot)) return new Response("noVNC not installed", { status: 404 });
      const rel = decodeURIComponent(url.pathname.slice("/screen/".length)) || "vnc.html";
      return sendFile(novncRoot, rel);
    }

    let rel = decodeURIComponent(url.pathname);
    if (rel === "/") rel = "/index.html";
    return sendFile(root, rel);
  },
  websocket: {
    open(ws) {
      const client = ws.data;
      Bun.connect({
        hostname: "127.0.0.1",
        port: vncPort,
        socket: {
          open(socket) {
            client.tcp = socket;
            for (const chunk of client.queue) socket.write(chunk);
            client.queue.length = 0;
          },
          data(_socket, data) {
            ws.send(data);
          },
          close() {
            try { ws.close(); } catch (e) {}
          },
          error() {
            try { ws.close(); } catch (e) {}
          },
          drain() {}
        }
      }).catch(() => ws.close());
    },
    message(ws, message) {
      const client = ws.data;
      const data = typeof message === "string" ? Buffer.from(message) : message;
      if (client.tcp) client.tcp.write(data);
      else client.queue.push(data);
    },
    close(ws) {
      const client = ws.data;
      if (client.tcp) {
        try { client.tcp.end(); } catch (e) {}
      }
    }
  }
});

// Touch net so bundlers keep the require above (kept for clarity of the TCP target).
void net;

console.log(`Preview server on http://0.0.0.0:${port}`);
