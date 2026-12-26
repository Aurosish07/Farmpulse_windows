// Run against the staged production site, using the same session gate as Electron.
const { chromium } = require('../stage/web/node_modules/playwright');
const { launch } = require('../desktop/services.cjs');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');

async function main() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'FarmPulses-e2e-'));
  const app = await launch(path.resolve(__dirname, '../stage'), home,
    error => { console.error(error); process.exitCode = 1; }, process.env.FARM_TEST_PYTHON);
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
      const password = require('node:crypto').randomUUID();
      const fields = {farm:'Demo Orchard', name:'Owner', phone:'9000000000',
        email:'demo@example.org', password, confirm:password};
      for (const [key, value] of Object.entries(fields)) {
        await page.fill('[name="' + key + '"]', value);
      }
      await page.click('form button');
      await page.waitForURL('**/login');
      await page.fill('[name=email]', fields.email);
      await page.fill('[name=password]', password);
      await page.press('[name=password]', 'Enter');
      await page.getByText('Demo Orchard', {exact:true}).first().click();
      await page.waitForURL('**/dashboard');
      await page.getByText('Offline mode', {exact:true}).waitFor();
      assert.deepEqual(errors, []);
      console.log('PASS: offline setup, login, farm selection, dashboard');
    } catch (error) {
      console.error(page.url(), errors, (await page.locator('body').innerText()).slice(0,400));
      throw error;
    }
  } finally {
    await browser?.close();
    app.stop();
    fs.rmSync(home, {recursive:true, force:true, maxRetries:10, retryDelay:200});
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
