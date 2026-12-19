// Small helper to inspect or drive the running test app through Chrome DevTools Protocol.
// The app must be started with tools/run-linux-headless.sh (port 9222).
// Usage: node tools/dev-cdp.js <targetMatch> "<js expression>"
//   targetMatch: part of the page URL or title (e.g. "rubika.ir" or "index.html")
const match = process.argv[2];
const expression = process.argv[3];

(async () => {
  const list = await (await fetch("http://127.0.0.1:9222/json/list")).json();
  const target = list.find(
    (t) => t.type !== "service_worker" && ((t.url || "").includes(match) || (t.title || "").includes(match))
  );
  if (!target) {
    console.error("Target not found for:", match);
    console.error(list.map((t) => `${t.type} | ${t.title} | ${t.url}`).join("\n"));
    process.exit(1);
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  let id = 1;
  const pending = new Map();
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
  });
  await new Promise((res, rej) => {
    ws.addEventListener("open", res);
    ws.addEventListener("error", rej);
  });
  const send = (method, params) =>
    new Promise((res) => {
      const mid = id++;
      pending.set(mid, res);
      ws.send(JSON.stringify({ id: mid, method, params: params || {} }));
    });
  const reply = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true
  });
  const result = reply.result && reply.result.result;
  if (reply.result && reply.result.exceptionDetails) {
    console.error("Exception:", JSON.stringify(reply.result.exceptionDetails.exception || reply.result.exceptionDetails));
    process.exit(1);
  }
  console.log(result && typeof result.value === "string" ? result.value : JSON.stringify(result && result.value, null, 2));
  ws.close();
})();
