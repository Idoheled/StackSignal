# Free-plan operations

StackSignal must remain on free service plans. Never enable a paid plan,
pay-as-you-go usage, or a billable fallback to resolve a quota problem. Preserve
articles, evaluations, feedback, saved references and the WhatsApp delivery
ledger. Ask the owner before deleting data or reducing useful collection or
notification frequency.

## Providers and verification

- Supabase shares an organization's egress allowance across its projects.
  Inspect the organization Usage page and each project's breakdown; database
  size is not an egress measurement. Free-plan exhaustion can restrict service
  even without charges.
- Keep Cloudflare Workers and Observability on Free. Verify subscription status
  in the dashboard; the deployed code cannot establish account billing status.
  A deployment token may lack permission to read subscriptions.
- `WRANGLER_WRITE_LOGS=false` controls local deployment-tool logs. It does not
  disable hosted Workers Logs or Observability ingestion.
- Existing Gemini and search request budgets remain independent of hosting
  quotas. Keep their provider accounts free; application request ceilings do
  not prove the provider's billing plan.

## Reducing repeated transfer

The collector previously downloaded the oldest 500 pending article records on
each collection/evaluation pass, then filtered their public excerpts in
JavaScript. Complete excerpts could therefore be transferred repeatedly even
when they did not need enrichment. Provider dashboards are the authoritative
source for billed usage; serialized payload sizes alone are not billing data.

`ss_public_input_candidates()` now applies the same oldest-500 window, 1,800
UTF-16-unit cutoff and first-eight limit inside PostgreSQL. Only selected rows
cross the Data API. The function is read-only, uses the caller's permissions,
and is executable only by `service_role`. The collector keeps its URL checks,
content-hash guards, queue operations and original schedules.

Ignored table-write responses request `return=minimal`. Evaluation's
compare-and-set update explicitly keeps `return=representation`, because the
returned rows establish whether that review won a race. RPC result bodies and
provider quota reservations retain their existing behavior.

The workspace refreshes every minute while visible, and immediately when a
hidden tab becomes visible again. Hidden tabs no longer trigger background
feed, folder, source and statistics requests.

The health monitor and watchdog combine adjacent database requests through
`ss_ops_reconcile_snapshot()`, `ss_ops_observe_claim()` and
`ss_platform_context_limited()`. They retain the existing minute schedules,
authenticated probes, incident leases, signed receipts and rate limit. This
also reduces the API requests that generate provider access logs. Ordinary
second-stage SQL errors return bounded failure markers while preserving the
successful first stage; cancellation still follows PostgreSQL transaction
rollback behavior.

## Rollout and checks

1. Apply the additive `bound_public_input_transfer` and
   `consolidate_operational_requests` migrations before deploying their callers.
   These migrations do not delete or rewrite existing data.
2. Deploy `collector`, `whatsapp-dispatcher` and `platform-context` with their
   existing custom-secret/signature authentication and `verify_jwt=false`.
   Retain existing secrets, dependencies and cron schedules.
3. Deploy the website through the normal verified `main` workflow.
4. Confirm collection/evaluation successes, the new RPC's service-only grants,
   and continued WhatsApp delivery. Verify that old bulk extraction GETs have
   stopped, then compare the next full day's project egress and log ingestion.
5. Recheck the shared organization budget before its billing-cycle reset.

Rollback the changed Edge Functions to their prior versions before removing
their new RPCs. The RPCs can safely remain present if the callers are rolled
back. No restoration of article data is needed because this change does not
delete or rewrite it.

## Investigating disk I/O warnings

Database size, query buffer accesses and physical disk I/O measure different
things. Check the Supabase Disk IO Balance chart for the alert window, alongside
CPU, memory/swap and throughput/IOPS. The connector's healthy project status
does not prove that the burst budget has recovered. The balance is not exposed
by the Metrics API. Compare query-statistics deltas rather than treating totals
since the last reset as today's load. Do not reset production statistics.

Review coverage now materializes narrow policy flags, and checks the frozen
review cohort only for unreviewed rows. Release-channel filtering returns early
for stable releases and calculates a prerelease's project identity once before
checking watch preferences. The policies, output fields and access grants are
unchanged; no article bodies are materialized or cached by this change.

The collector, evaluator and internal-review cron jobs already prune their own
completed history older than seven days. `ss_private.prune_cron_history()` gates
that existing cleanup to once per hour per job, using the atomic budget ledger.
The five-minute jobs still invoke their HTTP endpoints on every tick. Cleanup
can now lag its seven-day cutoff by up to one hour under normal scheduling.
This does not introduce retention for dispatcher or orphaned cron history.

Apply `reduce_monitor_query_work`, then the `bound_cron_retention_work` helper
and its matching hosted rollout. The hosted script changes only recognized
cleanup prefixes, preserves job IDs/schedules/enabled state and HTTP command
tails, and fails on unfamiliar commands. Run it after the existing cron setup
scripts on a fresh installation. It makes no immediate deletions.

Verify output parity, policy tests, unchanged cron HTTP command hashes and a
natural collection/evaluation/review cycle. Confirm that repeated ticks skip
the cleanup scan, then compare the next comparable resource-chart window.
Fewer shared-buffer accesses demonstrate reduced query work, not a measured
percentage reduction in physical I/O.

To roll back, restore the prior two function definitions from Git and restore
each job's recorded original command using `cron.alter_job`. Keep job IDs,
schedules, active states, Vault references and HTTP bodies unchanged. The
unused invoker-only cleanup helper may remain; no data restore is needed.

## Cleanup is a separate decision

Operational tables retain metrics for 30 days, traces for 14 days/up to 100,000
events, and run records for 30 days/up to 20,000 records. Any change to these
policies, or a new cron-history retention policy, requires a separate owner
decision. Do not delete article or review history to address egress: removing
stored data does not undo bandwidth already used. Keep account identifiers,
billing screenshots and live usage measurements out of this public repository.
