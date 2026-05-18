const http = require("http");
const net = require("net");
const { URL } = require("url");

const listenHost = process.env.CODEX_PROXY_HOST || "0.0.0.0";
const listenPort = Number(process.env.CODEX_PROXY_PORT || 8888);

const allowedHosts = new Set([
  "api.openai.com",
  "auth.openai.com",
  "chatgpt.com",
  "cdn.openai.com",
  "oaistatic.com",
  "openai.com",
  "registry.npmjs.org",
]);

function isAllowed(hostname) {
  const host = String(hostname || "").toLowerCase();
  return allowedHosts.has(host) || host.endsWith(".openai.com") || host.endsWith(".oaistatic.com");
}

function deny(socketOrResponse, message) {
  const body = `Codex proxy denied: ${message}\n`;
  if (typeof socketOrResponse.writeHead === "function") {
    socketOrResponse.writeHead(403, { "content-type": "text/plain" });
    socketOrResponse.end(body);
  } else {
    socketOrResponse.write(`HTTP/1.1 403 Forbidden\r\ncontent-length: ${Buffer.byteLength(body)}\r\n\r\n${body}`);
    socketOrResponse.destroy();
  }
}

const server = http.createServer((req, res) => {
  let target;
  try {
    target = new URL(req.url);
  } catch {
    deny(res, `bad URL ${req.url}`);
    return;
  }

  if (!isAllowed(target.hostname)) {
    deny(res, target.hostname);
    return;
  }

  const proxyReq = http.request(
    {
      protocol: target.protocol,
      hostname: target.hostname,
      port: target.port || (target.protocol === "https:" ? 443 : 80),
      family: 4,
      method: req.method,
      path: `${target.pathname}${target.search}`,
      headers: req.headers,
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res);
    },
  );

  proxyReq.on("error", (err) => {
    res.writeHead(502, { "content-type": "text/plain" });
    res.end(`Codex proxy upstream error: ${err.message}\n`);
  });

  req.pipe(proxyReq);
});

server.on("connect", (req, clientSocket, head) => {
  const [hostname, rawPort] = req.url.split(":");
  const port = Number(rawPort || 443);

  if (!isAllowed(hostname)) {
    deny(clientSocket, hostname);
    return;
  }

  const upstream = net.connect({ port, host: hostname, family: 4 }, () => {
    clientSocket.write("HTTP/1.1 200 Connection Established\r\n\r\n");
    if (head && head.length) upstream.write(head);
    upstream.pipe(clientSocket);
    clientSocket.pipe(upstream);
  });

  upstream.on("error", (err) => {
    const body = `Codex proxy CONNECT error: ${err.message}\n`;
    clientSocket.write(`HTTP/1.1 502 Bad Gateway\r\ncontent-length: ${Buffer.byteLength(body)}\r\n\r\n${body}`);
    clientSocket.destroy();
  });
});

server.listen(listenPort, listenHost, () => {
  console.log(`Codex OpenAI proxy listening on ${listenHost}:${listenPort}`);
});
