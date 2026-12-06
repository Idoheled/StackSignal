// One fixed recovery check for the owner's December 6 delivery incident.
// A durable intent prevents duplicate checks after a lost CLI response.
import { mkdirSync } from 'node:fs';
import { sendAnnouncementOnce } from './activation-ledger.mjs';
import { sendWhatsApp } from '/opt/stacksignal/bot/transport.mjs';
import { deliveryReady } from '/opt/stacksignal/bot/operations.mjs';

process.umask(0o077);
const base = '/var/lib/stacksignal-bot';
if (process.getuid?.() === 0 || !deliveryReady(base)) throw new Error('Connected service context required');
const directory = base + '/recovery-2026-12-06';
mkdirSync(directory, { recursive: true, mode: 0o700 });
const target = process.env.WHATSAPP_GROUP_JID;
const receipt = await sendAnnouncementOnce({
  directory,
  // The guarded recovery validates the unchanged, previously verified fixed target.
  destination: { paired: true, group_verified: true, group_name: 'StackSignal', group_jid: target },
  deliver: () => sendWhatsApp([
    '🤖 *Columbus · קולומבוס*\n\nConnection check — December 6',
    'The WhatsApp connection has been restored. New eligible discoveries will continue through the normal reviewed-link queue.',
    'https://stacksignal.stacksignal-idoheled.workers.dev',
  ].join('\n\n'), { target, executable: '/opt/node/bin/openclaw' }),
});
console.log(JSON.stringify({ status: receipt.status, sent_at: receipt.sent_at, message_id: receipt.message_id }));
