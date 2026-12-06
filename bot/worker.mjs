export async function processNext(store, { generate, deliver, ready = () => true, now = Date.now } = {}) {
  // No transport call has started: keep work retryable while the listener is down.
  if (!await ready()) return false;
  const row = store.claim(now());
  if (!row) return false;
  let message;
  try { message = row.message || await generate(JSON.parse(row.payload)); }
  catch { store.retryGeneration(row.id, now()); return true; }
  if (!await ready()) { store.deferTransport(row.id, message, now()); return true; }
  if (!store.prepareSend(row.id, message, now())) return true;
  try {
    const id = await deliver(message);
    if (!store.confirm(row.id, id, now())) store.uncertain(row.id, now());
  } catch { store.uncertain(row.id, now()); }
  return true;
}
