// Baileys' repository constant can lag WhatsApp's accepted client revision.
// Do not announce a retired version or log provider responses/identities.
export async function currentWhatsAppVersion(fetchVersion, { timeoutMs = 10_000 } = {}) {
  const controller = new AbortController();
  let timer;
  try {
    const result = await Promise.race([
      fetchVersion({ signal: controller.signal }),
      new Promise((_, reject) => {
        timer = setTimeout(() => { controller.abort(); reject(new Error('whatsapp_version_timeout')); }, timeoutMs);
      }),
    ]);
    if (result?.isLatest !== true || !Array.isArray(result.version) || result.version.length !== 3 ||
        result.version[0] !== 2 || result.version[1] !== 3000 ||
        !result.version.every(n => Number.isSafeInteger(n) && n > 0))
      throw new Error('whatsapp_live_version_unavailable');
    return { version: result.version };
  } finally { clearTimeout(timer); controller.abort(); }
}
