// Only a short-lived random session key and its expiry are kept in script cache.
function doPost(event) {
  const token = event.postData.contents;
  if (!/^[a-f0-9]{32}$/.test(token)) return reply({error: 'invalid'});
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(4000)) return reply({error: 'busy'});
  try {
    const cache = CacheService.getScriptCache();
    const active = JSON.parse(cache.get('active') || '{}');
    const now = Date.now();
    for (const id of Object.keys(active)) {
      if (active[id] <= now) delete active[id];
    }
    if (!active[token] && Object.keys(active).length >= 1500) return reply({error: 'capacity'});
    active[token] = now + 180000;
    cache.put('active', JSON.stringify(active), 180);
    return reply({count: Object.keys(active).length});
  } finally {
    lock.releaseLock();
  }
}
function reply(value) {
  return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON);
}
