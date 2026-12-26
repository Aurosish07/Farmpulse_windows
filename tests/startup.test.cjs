const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('../desktop/services.cjs');

test('a failed web child reports its startup error and stops the other child', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'FarmPulses startup '));
  t.after(() => fs.rm(dir, {recursive:true, force:true}));
  await fs.mkdir(path.join(dir, 'site'));
  await fs.mkdir(path.join(dir, 'backend'));
  await fs.writeFile(path.join(dir, 'backend', 'launch.py'), 'process.stdin.resume();');
  await fs.writeFile(path.join(dir, 'site', 'server.js'),
    "console.error('missing test asset'); process.exitCode = 7;");
  await assert.rejects(launch(dir, dir, assert.fail, process.execPath),
    /Web interface stopped \(7\)[\s\S]*missing test asset/);
});
