const { spawn } = require('node:child_process');
const { createInterface } = require('node:readline');
const path = require('node:path');
const crypto = require('node:crypto');
const { gateway } = require('./gateway.cjs');

async function launch(root, home, onFailure, python, node = process.execPath) {
  const token = crypto.randomBytes(32).toString('hex');
  const children = new Set();
  let proxy, stopping;
  function stop() {
    if (stopping) return stopping;
    proxy?.close();
    proxy?.closeAllConnections();
    stopping = Promise.all(Array.from(children, child => new Promise(resolve => {
      child.once('close', resolve);
      child.stdin.end();
      const timeout = setTimeout(() => {
        if (child.exitCode === null) child.kill();
      }, 15000);
      timeout.unref();
      child.once('close', () => clearTimeout(timeout));
    })));
    return stopping;
  }
  function run(executable, args, env, api) {
    return new Promise((resolve, reject) => {
      const environment = {...process.env, ...env};
      delete environment.ELECTRON_RUN_AS_NODE;
      delete environment.NODE_OPTIONS;
      delete environment.NODE_PATH;
      const child = spawn(executable, args, {
        cwd: path.dirname(args[0] || executable), windowsHide: true, env: environment
      });
      let detail = '';
      child.stderr.on('data', chunk => {
        detail = (detail + chunk.toString()).slice(-3000);
      });
      children.add(child);
      child.stdin.on('error', () => {});
      // Only the API receives the launch credential, over its private stdin.
      if (api) child.stdin.write(token + '\n');
      const name = api ? 'Database service' : 'Web interface';
      const timer = setTimeout(() => reject(Error(name + ' startup timed out')), 180000);
      child.once('error', e => { clearTimeout(timer); reject(e); });
      child.once('close', code => {
        clearTimeout(timer);
        children.delete(child);
        const error = Error(name + ' stopped (' + code + ')\n' + detail.replaceAll(token, '[redacted]'));
        if (!stopping) {
          reject(error);
          if (proxy) onFailure(error);
        }
      });
      createInterface({input: child.stdout}).on('line', line => {
        const match = /^READY (\d+)$/.exec(line);
        if (match) {
          clearTimeout(timer);
          resolve(Number(match[1]));
        }
      });
    });
  }
  try {
    const binary = path.join(root, 'api', process.platform === 'win32' ? 'farm-api.exe' : 'farm-api');
    const [api, web] = await Promise.all([
      run(python || binary, python ? [path.join(root, 'backend', 'launch.py')] : [], { FARM_HOME: home }, true),
      run(node, [path.join(root, 'site', 'server.js')], {
        NODE_ENV: 'production', HOSTNAME: '127.0.0.1',
        NEXT_TELEMETRY_DISABLED: '1', PORT: '0'
      }, false)
    ]);
    proxy = await gateway(api, web, token);
    const origin = 'http://127.0.0.1:' + proxy.address().port;
    const headers = {'X-Farm-Session': token};
    const result = await fetch(origin + '/desktop/status/', {headers, signal: AbortSignal.timeout(15000)});
    if (!result.ok) throw Error('Could not open the local database');
    const {setup} = await result.json();
    return {origin, token, stop, start: setup ? '/desktop/setup/' : '/login'};
  } catch (error) {
    await stop();
    throw error;
  }
}

module.exports = { launch };
