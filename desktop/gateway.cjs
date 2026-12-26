const http = require('node:http');
const { once } = require('node:events');

// Give the renderer one origin. Never forward the launch credential to Next.
async function gateway(api, web, token) {
  const server = http.createServer((req, res) => {
    const host = '127.0.0.1:' + server.address().port;
    if (req.headers.host !== host || req.headers['x-farm-session'] !== token ||
        (req.headers.origin && req.headers.origin !== 'http://' + host) ||
        !/^\/(?![\\/])/.test(req.url)) {
      res.writeHead(403).end();
      return;
    }
    const backend = /^\/(api|desktop|media)\//.test(req.url);
    const headers = { ...req.headers, connection: 'close' };
    if (!backend) delete headers['x-farm-session'];
    const upstream = http.request({
      hostname: '127.0.0.1', port: backend ? api : web,
      method: req.method, path: req.url, headers, agent: false
    }, response => {
      res.writeHead(response.statusCode, {
        ...response.headers, 'cache-control': 'no-store',
        'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer'
      });
      response.on('error', () => res.destroy());
      response.pipe(res);
    });
    upstream.on('error', () => {
      if (!res.headersSent) res.writeHead(502);
      res.end();
    });
    req.on('aborted', () => upstream.destroy());
    req.pipe(upstream);
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  return server;
}

module.exports = { gateway };
