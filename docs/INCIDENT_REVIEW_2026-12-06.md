# Columbus delivery interruption — December 1–6, 2026

## Impact and evidence

The last confirmed content alert before the interruption reached the provider at **December 1, 00:16:02 UTC / 02:16:02 Israel**. Discovery, review and the minute dispatcher continued; the WhatsApp listener stopped reconnecting inside an otherwise running OpenClaw service. Ollama remained healthy. No paired identity reset was necessary.

At the initial December 6 checkpoint, PostgreSQL held 1,231 confirmed content notifications and 215 delivery holds requiring attention. The VM ledger held 1,290 confirmed sends and 223 uncertain records, including operational events. These are different ledgers/scopes, not contradictory totals. Historical records were preserved and no uncertain send was automatically replayed.

The first guarded restart installed the queue protection but did **not** restore WhatsApp. Its encrypted report showed `running=true`, `connected=false`, and registered credentials. This distinguishes a live process from a usable channel.

## Cause and correction

The pinned WhatsApp package called Baileys `fetchLatestBaileysVersion()`, which reads a repository constant. WhatsApp retired the advertised revision around November 30–December 1. The upstream [Baileys report](https://github.com/WhiskeySockets/Baileys/issues/2943) and [OpenClaw release correction](https://docs.openclaw.ai/releases/2026.12.1) describe the same reconnect failure. A restart alone reused the rejected revision.

The correction obtains the live WhatsApp Web revision through `fetchLatestWaWebVersion()`, bounded to ten seconds. It rejects malformed responses and stale fallback versions. The original socket source hash is checked before applying the change; only recognized prior StackSignal adapters can upgrade. The fixed-group pre-decryption filter, disabled history and tools, local Qwen model, pairing and routing remain unchanged.

The delivery worker now requires a connected heartbeat no older than two minutes before claiming work and again after generation. A disconnect keeps the same event queued, retaining any prepared summary without consuming retry attempts. A failure after transport starts still creates an uncertain hold; readiness is not an exactly-once delivery guarantee.

## Verified restoration

[Recovery run 47641910950](https://github.com/Idoheled/StackSignal/actions/runs/47641910950) installed the reviewed adapter on the existing VM. WhatsApp connected with the existing identity, all four services were active, and the single recovery check received a provider-confirmed receipt at **December 6, 11:07:39 UTC / 13:07:39 Israel**. A real queued notification also resumed generation after the connection returned. This contrasts with the earlier restart using the stale revision, which remained disconnected.

## Separate collection defect

One arXiv URL used an extensionless `/pdf/` path. The collector treated its binary response as text, and its job exhausted retries with a database-write failure. Version 38 fetches the HTML abstract for recognized arXiv PDF links, preserving the original stored URL, and rejects PDF content before text ingestion. An unavailable alternate abstract does not prove the original link is dead.

Only the identified failed job was retried. The **11:00 UTC December 6** natural cycle completed it: the original URL remained intact and 1,068 characters of clean public input were captured. Collection, evaluation and internal review succeeded; all 89 active watches had no errors or overdue scans, and failed jobs were zero at that checkpoint. Future-dated pending jobs are normal scheduling.

## Validation and operating limits

- Queue tests cover disconnection before claim, disconnection during generation, persistence, reconnect and a single delivery of the retained event.
- Version tests cover the live revision, stale fallback, malformed response and timeout; adapter checks cover original provenance, prior-boundary upgrade, idempotence and drift rejection.
- The dependency update resolves the ten pending Dependabot proposals as one compatible set. The reviewed lockfile passes audit with zero advisories, peer checks, types, application/bot/database tests, build, client-boundary checks and the CI browser suite.
- The existing optional ESLint backlog remains 202 errors and 15 warnings, unchanged from the prior baseline. It is not represented as a clean check.
- WhatsApp history collection remains disabled. The delivery investigation uses private durable receipts and aggregate runtime state; it does not export conversations.
- The 215 historical content holds are intentionally preserved. Reconcile them against confirmed provider/group evidence before any individual replay.

The authoritative live rollout evidence is recorded in [Operations](OPERATIONS.md). A source merge, successful maintenance process, public liveness endpoint or old test receipt alone does not establish current delivery health.


## Follow-up: operational notice treated as a question

The recovery announcement began with `Columbus connection check`, matching the ordinary question prefix. A failed question was recorded at 11:07:31 UTC, matching that send's timing; the owner reported no question preceding the failure notice. Read-only diagnostic run [47645566219](https://github.com/Idoheled/StackSignal/actions/runs/47645566219) matched the durable provider receipt directly to the failed question ID, confirming that the recovery notice caused the unsolicited failure reply without retrieving chat history.

The fix records outbound IDs before sending and rejects matching echoes before question parsing. This preserves real linked-phone questions, which also carry `fromMe=true`. The recovery announcement now uses the robot signature. A real gateway canary deliberately matches the command prefix and must be recorded as an outbound echo, never a question.

The owner also confirmed that the linked-device inactivity warning remained after reconnect. The client was configured for unavailable presence, but the read-only diagnostic found missing own-profile name metadata. The pinned Baileys API silently skips presence updates when that name is absent; a live connection alone did not establish device activity. Version 0.4.3 adds a brief standard activity refresh and a bounded listener watchdog. Successful rollout [47646561423](https://github.com/Idoheled/StackSignal/actions/runs/47646561423) verified acknowledged activity, preserved pairing, exercised model/catalog behavior, own-echo suppression, restart recovery and 223 unchanged uncertain-delivery records. After rollout, the owner independently confirmed that the phone UI’s Mac-device expiry warning disappeared. WhatsApp still controls session revocation; these specific failure paths are guarded, not a promise of indefinite pairing.

## Follow-up: connected socket with no incoming phone commands

The fresh `Columbus help` phone test still produced no reply after the activity fix. [Read-only run 47647396644](https://github.com/Idoheled/StackSignal/actions/runs/47647396644) confirmed the command had not reached the question handler. The heartbeat and activity were healthy, but incoming counters stopped advancing immediately after reconnect. The watchdog passed its startup grace; that proved its operation, not inbound delivery.

The pre-decryption filter copied the pinned library's error-500 acknowledgement for intentionally ignored messages. Upstream [#2779](https://github.com/WhiskeySockets/Baileys/pull/2779) documents that a failed acknowledgement can leave a status packet pending and withhold the remaining offline queue, including the owner's device-sync messages. The pinned rc14 also lacks the top-level status handler described in [#2858](https://github.com/WhiskeySockets/Baileys/issues/2858). [PR #57](https://github.com/Idoheled/StackSignal/pull/57) plain-acknowledges ignored message and status envelopes using routing metadata only. It also makes completed incoming delivery a readiness requirement, resets it after transport ACK failure, and lets the bounded watchdog recover an open-but-blocked listener. Live confirmation is recorded in Operations.

The first live ACK repair released thousands of held envelopes and incoming group traffic. Its two-minute startup deadline was insufficient for the accumulated queue, so it rolled back safely. After allowing a bounded longer startup window, [rollout 47648753659](https://github.com/Idoheled/StackSignal/actions/runs/47648753659) passed incoming-queue completion after both startup and restart. The signed ledger recorded a real group question and successful reply as reception resumed. No historical outgoing delivery hold was replayed.
