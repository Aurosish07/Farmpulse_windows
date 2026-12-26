const { app, BrowserWindow, dialog, session } = require('electron');
const path = require('node:path');
const { launch } = require('./services.cjs');
let win, services, closing = false;

function fail(error) {
  if (closing) return;
  closing = true;
  if (process.env.FARM_PACKAGED_TEST === '1') {
    require('node:fs').writeFileSync(path.join(process.env.LOCALAPPDATA, 'startup-error.txt'), error.stack || error.message);
  } else dialog.showErrorBox('FarmPulses could not continue', error.message + '\nYour records remain in the local data folder.');
  app.quit();
}

async function open() {
  const root = app.isPackaged ? process.resourcesPath : path.resolve(__dirname, '../stage');
  const home = path.join(process.env.LOCALAPPDATA, 'FarmPulses', 'Data');
  const profile = session.fromPartition('farm', {cache: false});
  profile.setPermissionRequestHandler((_wc, _permission, respond) => respond(false));
  win = new BrowserWindow({
    width: 1320, height: 860, minWidth: 900, minHeight: 680, autoHideMenuBar: true,
    title: 'FarmPulses', backgroundColor: '#edf4ed',
    webPreferences: {session: profile, nodeIntegration: false, contextIsolation: true, sandbox: true}
  });
  await win.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(
    '<style>body{display:grid;place-content:center;background:#edf4ed;height:90vh;color:#18543e;font:18px Segoe UI;text-align:center}</style><h1>FarmPulses</h1>Opening your local records…'
  ));
  const node = app.isPackaged ? path.join(root, 'node.exe') : process.env.npm_node_execpath || 'node';
  services = await launch(root, home, fail, undefined, node);
  if (closing) return services.stop();
  const { origin, token, start } = services;
  const local = url => url.startsWith(origin + '/');
  profile.webRequest.onBeforeRequest((details, done) => {
    done({cancel: !local(details.url) && !/^(data:|blob:)/.test(details.url)});
  });
  profile.webRequest.onBeforeSendHeaders((details, done) => {
    if (local(details.url)) details.requestHeaders['X-Farm-Session'] = token;
    done({requestHeaders: details.requestHeaders});
  });
  win.webContents.on('will-navigate', (event, url) => {
    if (!local(url)) event.preventDefault();
  });
  win.webContents.setWindowOpenHandler(({url}) => {
    if (url.startsWith(origin + '/media/')) win.webContents.downloadURL(url);
    return {action: 'deny'};
  });
  await win.loadURL(origin + start);
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => {
    if (win && !win.isDestroyed()) { win.restore(); win.focus(); }
  });
  app.on('before-quit', () => { closing = true; services?.stop(); });
  app.on('window-all-closed', () => app.quit());
  app.whenReady().then(open).catch(fail);
}
