const fs = require('node:fs/promises');
const path = require('node:path');

// Both trees are already production builds. Preserve .next, nested dependencies
// and PyInstaller's _internal directory without applying Electron file filters.
async function copyServices(stage, resources, node, license, windows) {
  for (const dir of ['api', 'site']) {
    await fs.cp(path.join(stage, dir), path.join(resources, dir), {recursive:true, dereference:true});
  }
  const runtime = windows ? 'node.exe' : 'node';
  await fs.copyFile(node, path.join(resources, runtime));
  await fs.copyFile(license, path.join(resources, 'NODE-LICENSE.txt'));
  for (const file of [runtime, windows ? 'api/farm-api.exe' : 'api/farm-api',
                      'site/server.js', 'site/.next/BUILD_ID', 'site/.next/static',
                      'site/node_modules/next/dist/server/lib/start-server.js']) {
    await fs.access(path.join(resources, file));
  }
}

module.exports = async ({appOutDir, packager}) => {
  if (process.platform !== 'win32' || process.arch !== 'x64') {
    throw Error('Use x64 Node on Windows to package the Windows runtime');
  }
  const stage = path.join(packager.projectDir, 'stage');
  const license = path.join(stage, 'NODE-LICENSE.txt');
  try {
    await fs.copyFile(path.join(path.dirname(process.execPath), 'LICENSE'), license);
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    const response = await fetch('https://raw.githubusercontent.com/nodejs/node/' + process.version + '/LICENSE');
    if (!response.ok) throw Error('Cannot obtain Node license: ' + response.status);
    await fs.writeFile(license, await response.text());
  }
  await copyServices(stage, path.join(appOutDir, 'resources'), process.execPath, license, true);
};
module.exports.copyServices = copyServices;
