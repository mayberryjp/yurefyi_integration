// Local test server only. Data and cursors are lost when this process stops.
const http = require("node:http");
const { randomUUID } = require("node:crypto");

const earthquakes = new Map();
const changes = [];
const generation = randomUUID();
const port = Number(process.env.PORT || 8099);
const host = process.env.HOST || "127.0.0.1";
const cursorFor = (index) => `${generation}:${index}`;

function reply(res, status, body, headers = {}) {
  res.writeHead(status, { "Content-Type": "application/json", ...headers });
  res.end(body === null ? undefined : JSON.stringify(body));
}

http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");
  if (req.method === "GET" && url.pathname === "/v1/snapshot") {
    return reply(res, 200, { cursor: cursorFor(changes.length), earthquakes: [...earthquakes.values()] });
  }
  if (req.method === "GET" && url.pathname === "/v1/earthquake-changes") {
    const value = url.searchParams.get("after");
    const prefix = `${generation}:`;
    const index = value?.startsWith(prefix) ? value.slice(prefix.length) : "";
    if (!/^\d+$/.test(index) || Number(index) > changes.length) {
      return reply(res, 410, { error: "cursor_expired" });
    }
    const cursor = Number(index);
    const page = changes.slice(cursor, cursor + 50);
    const next = cursor + page.length;
    const etag = `"${cursor}-${changes.length}"`;
    if (req.headers["if-none-match"] === etag) return reply(res, 304, null, { ETag: etag });
    return reply(res, 200, { changes: page, next_cursor: cursorFor(next), has_more: next < changes.length }, { ETag: etag });
  }
  if (req.method === "POST" && url.pathname === "/mock/change") {
    let data = "";
    req.on("data", (chunk) => { data += chunk; });
    req.on("end", () => {
      try {
        const change = JSON.parse(data);
        if (!["created", "updated", "cancelled"].includes(change.type) || !change.earthquake?.id) {
          return reply(res, 400, { error: "invalid change" });
        }
        if (change.type === "cancelled") earthquakes.delete(change.earthquake.id);
        else earthquakes.set(change.earthquake.id, change.earthquake);
        changes.push(change);
        reply(res, 201, { cursor: cursorFor(changes.length) });
      } catch {
        reply(res, 400, { error: "invalid JSON" });
      }
    });
    return;
  }
  reply(res, 404, { error: "not_found" });
}).listen(port, host, () => console.log(`Mock API listening on http://${host}:${port}`));
