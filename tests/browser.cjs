// Run against the staged production site, using the same session gate as Electron.
const { chromium } = require('../stage/web/node_modules/playwright');
const { cleanProfile } = require('./cleanup.cjs');
const { launch } = require('../desktop/services.cjs');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');

async function exercise(page) {
  const password = require('node:crypto').randomUUID();
  const fields = {farm:'Demo Orchard', name:'Owner', phone:'9000000000',
    email:'demo@example.org', password, confirm:password};
  for (const [key, value] of Object.entries(fields)) {
    await page.fill('[name="' + key + '"]', value);
  }
  await page.click('form button');
  await page.waitForURL('**/login');
  await signIn(page, fields);
  return fields;
}

async function signIn(page, {email, password, farm}) {
  await page.fill('[name=email]', email);
  await page.fill('[name=password]', password);
  await page.press('[name=password]', 'Enter');
  await page.getByText(farm, {exact:true}).first().click();
  await page.waitForURL('**/dashboard');
  await page.getByText('Offline mode', {exact:true}).waitFor();
}

async function packaged(executablePath, home) {
  const { _electron } = require('../stage/web/node_modules/playwright');
  const open = () => _electron.launch({
    executablePath, args: ['--user-data-dir=' + path.join(home, 'Profile')],
    env: { ...process.env, FARM_PACKAGED_TEST: '1', LOCALAPPDATA: home, APPDATA: home }
  });
  let app = await open();
  try {
    const page = await app.firstWindow();
    await page.waitForURL('**/desktop/setup/', {timeout:180000});
    const credentials = await exercise(page);
    await app.close();
    app = await open();
    const restarted = await app.firstWindow();
    await restarted.waitForURL('**/login', {timeout:180000});
    await signIn(restarted, credentials);
    console.log('PASS: setup, sign-in and farm persistence after restart on',
                os.platform(), os.release(), os.arch());
  } finally {
    await app.close();
  }
}

async function main() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'FarmPulses-e2e-'));
  try {
    if (process.argv[2]) await packaged(path.resolve(process.argv[2]), home);
    else await browserTest(home);
  } catch (error) {
    const report = path.join(home, 'startup-error.txt');
    if (fs.existsSync(report)) console.error('FarmPulses startup failed:', fs.readFileSync(report, 'utf8'));
    throw error;
  } finally {
    await cleanProfile(home);
  }
}

async function browserTest(home) {
  const app = await launch(path.resolve(process.env.FARM_TEST_ROOT || path.join(__dirname, '../stage')), home,
    error => { console.error(error); process.exitCode = 1; }, process.env.FARM_TEST_PYTHON, process.env.FARM_TEST_NODE);
  let browser;
  try {
    browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined});
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    page.on('response', r => { if (r.status() >= 400) errors.push([r.status(), r.url()]); });
    await page.route('**/*', route => {
      const request = route.request();
      if (!request.url().startsWith(app.origin + '/')) {
        errors.push('External request blocked: ' + request.url());
        return route.abort();
      }
      return route.continue({headers:{...request.headers(), 'x-farm-session':app.token}});
    });
    try {
      await page.goto(app.origin + app.start);
      await exercise(page);
      assert.deepEqual(errors, []);
      console.log('PASS: offline setup, login, farm selection, dashboard');
    } catch (error) {
      console.error(page.url(), errors, (await page.locator('body').innerText()).slice(0,400));
      throw error;
    }
  } finally {
    try { await browser?.close(); }
    finally { await app.stop(); }
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
