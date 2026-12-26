const { test } = require('node:test');
const assert = require('node:assert/strict');
const { cleanProfile } = require('./cleanup.cjs');

test('report a locked temporary profile without failing a successful run', async t => {
  const warning = t.mock.method(console, 'warn', () => {});
  await cleanProfile('test-profile', async (home, options) => {
    assert.equal(home, 'test-profile');
    assert.ok(options.maxRetries > 0);
    throw Object.assign(new Error('locked'), {code:'EPERM'});
  });
  assert.equal(warning.mock.callCount(), 1);
});

test('unexpected cleanup errors still fail the test', async () => {
  await assert.rejects(cleanProfile('test-profile', async () => {
    throw Object.assign(new Error('disk failure'), {code:'EIO'});
  }), {code:'EIO'});
});
