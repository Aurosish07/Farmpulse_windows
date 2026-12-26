const { rm } = require('node:fs/promises');

// Only used for temporary profiles created by the test harness.
async function cleanProfile(home, remove = rm) {
  try {
    await remove(home, {recursive: true, force: true, maxRetries: 8, retryDelay: 200});
  } catch (error) {
    if (!['EPERM', 'EBUSY', 'EACCES', 'ENOTEMPTY'].includes(error.code)) throw error;
    console.warn('Temporary test profile still locked (' + error.code + '), leaving it at', home);
  }
}

module.exports = { cleanProfile };
