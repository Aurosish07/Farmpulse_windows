const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { once } = require('node:events');
const { gateway } = require('../desktop/gateway.cjs');

test('deny foreign calls, route uploads unchanged, keep the session out of the web process', async t => {
  async function stub(name) {
    const server = http.createServer(async (req, res) => {
      let body = '';
      for await (const chunk of req) body += chunk;
      res.end(JSON.stringify([name, req.url, req.headers['x-farm-session'], body]));
    });
    t.after(() => server.close());
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    return server.address().port;
  }
  const proxy = await gateway(await stub('api'), await stub('web'), 'test');
  t.after(() => proxy.close());
  const base = 'http://127.0.0.1:' + proxy.address().port;
  const headers = {'X-Farm-Session':'test'};
  assert.equal((await fetch(base)).status, 403);
  assert.equal((await fetch(base, {headers:{...headers, Origin:'https://outside.invalid'}})).status, 403);
  for (const url of ['/api/list/?q=1', '/media/image.png', '/desktop/setup/']) {
    const response = await fetch(base + url, {headers, method:'POST', body:'hello'});
    assert.equal(response.headers.get('referrer-policy'), 'same-origin');
    assert.deepEqual(await response.json(), ['api', url, 'test', 'hello']);
  }
  for (const url of ['/farms/42/edit', '/_next/static/chunk.js']) {
    const response = await fetch(base + url, {headers});
    assert.deepEqual(await response.json(), ['web', url, null, '']);
  }
});
