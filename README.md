<p align="center">
  <img src="docs/assets/stacksignal-banner.png" alt="StackSignal — engineering intelligence, from silicon to tokens" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/Idoheled/StackSignal/actions/workflows/ci.yml"><img src="https://github.com/Idoheled/StackSignal/actions/workflows/ci.yml/badge.svg" alt="CI and Cloudflare status" /></a>
  <img src="https://img.shields.io/badge/access-invitation%20only-a9c9f7?style=flat-square&labelColor=151c29" alt="Invitation-only workspace" />
  <img src="https://img.shields.io/badge/runtime-Cloudflare%20Workers-f8b46a?style=flat-square&labelColor=151c29" alt="Cloudflare Workers runtime" />
  <img src="https://img.shields.io/badge/data-Supabase-8bd8b3?style=flat-square&labelColor=151c29" alt="Supabase data and identity" />
</p>

<p align="center">
  <strong>The right knowledge. Across the whole stack. In one team workspace.</strong><br />
  Follow the projects you depend on, discover the work you have not encountered, and turn useful links into shared engineering knowledge.
</p>

<p align="center">
  <a href="https://stacksignal.stacksignal-idoheled.workers.dev"><strong>Open StackSignal</strong></a> ·
  <a href="docs/ONBOARDING.md">Start here</a> ·
  <a href="docs/PRODUCT.md">Product guide</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/README.md">Documentation hub</a>
</p>

---

## Release 0.4.3 — Columbus session reliability

Columbus records its outgoing message IDs before transmission so its own operational notices cannot become questions, while preserving questions from the linked owner's phone. Transport acknowledgements unblock incoming delivery without reading private messages or statuses. A brief activity refresh on connection and every six hours addresses linked-device inactivity; a bounded watchdog checks both the heartbeat and incoming-queue readiness. Explicit session revocation still requires owner action.

The December 1 connection repair, safe notification queue, dependency maintenance and arXiv fixes from 0.4.2 remain included. See the [changelog](CHANGELOG.md), [incident review](docs/INCIDENT_REVIEW_2026-12-06.md) and [deployment checkpoints](docs/OPERATIONS.md). Release availability and VM rollout are verified separately.

## Why StackSignal exists

An AI infrastructure team works across hardware, lossless networking, Kubernetes, GPU scheduling, model serving and organizational traffic controls. A firmware change, an operator release or a new cache-routing technique can matter as much as a new model. Keeping up means following many publishers and projects while preserving the context that makes each discovery useful.

**StackSignal is a private engineering intelligence and knowledge workspace built for that entire chain, from silicon to tokens.** It collects public technical material, explains its relevance to the team's stack, and gives the team a searchable place to save, discuss and revisit it.

> **“I don't know what I don't know.”**
>
> Watch the known dependencies. Explore beyond them. Keep the original evidence close.

Discovery combines explicit source watches with public feeds, repository searches, GitHub daily/weekly top-five probes, official OpenShift release streams and genuine Tavily web search. GitHub suggestions must pass maintenance checks and useful review. Discovery shows only the latest approved release per project; older saved versions remain in the shared library. The existing collection has durable assistant decisions; Gemini evaluates newly discovered URLs. Review labels, dates and evidence survive redeployment and source refreshes. The shared library captures what people learn: a useful link becomes a saved reference, a discussion, or feedback that informs future ranking.

## A daily workflow

| Step | What the team gets |
| --- | --- |
| **Catch up** | A weekly feed of publisher-dated material, followed releases, recently discovered projects and documentation changes |
| **Understand** | Titles, source/author metadata when available, separate date fields, relevance reasons and supporting excerpts |
| **Decide** | Read the original; mark a suggestion helpful or not relevant; keep personal read state |
| **Keep** | Save a link in nested shared folders; search saved titles across the whole library or a folder subtree |
| **Collaborate** | Add team-visible comments and replies, or an author-private note |
| **Stay informed** | Columbus shares newly discovered, first-reviewed useful links and followed releases in the StackSignal WhatsApp group |
| **Improve coverage** | Submit a missed public link; administrators tune watches, priorities, queries and the technical profile |

Administrators and maintainers curate content. Read-only members browse and read it. See the [role matrix](docs/ONBOARDING.md#roles-and-permissions) before inviting colleagues.

## Coverage: one stack, many layers

| Layer | Examples of the knowledge StackSignal tracks |
| --- | --- |
| **Hardware and provisioning** | Cisco, Dell, HPE and NVIDIA; BIOS/PCIe/NUMA; firmware; Redfish; NetBox; Foreman |
| **Network and data movement** | RoCE, InfiniBand, GPUDirect, NCCL, DeepEP, PFC/ECN and rail alignment |
| **Platform and placement** | OpenShift/Kubernetes, operators, DRA/DRANET, KAI, NFD/NRO, nmstate, PerformanceProfile and RuntimeClass |
| **Serving and memory** | KServe, vLLM, llm-d, Dynamo, LWS, KV-cache offloading, LMCache, KVBM, NIXL and model loading |
| **Routing and operations** | Envoy Gateway, Agent Router, inference extensions, Kuadrant, token policies and observability |
| **Evidence and emerging work** | MLPerf, AIPerf, perftest, nccl-tests, DCGM, RDMA tooling, quantization, speculative decoding and adjacent AI tools |

The original import contains **136 public references in 29 folders**. A second additive batch brings kagent, Agentgateway, KV-cache research, collective kernels and additional issue/PR watches; see [repository discovery and release probes](docs/REPOSITORY_DISCOVERY.md). These are seed-library counts, not a live inventory. Watches and discovery preferences evolve through administration. [Coverage and provenance](docs/COVERAGE.md) explains the initial material and its review status.

## How everything connects

```mermaid
flowchart TD
  Team["Team members · phones and laptops"] --> Web["Cloudflare Worker · website and API"]
  Web --> Auth["Supabase Auth · identity and MFA"]
  Web --> Data["PostgreSQL · knowledge and permissions"]
  Schedule["Supabase Cron · five-minute tick"] --> Collector["Edge Function · bounded collection"]
  Public["Public feeds, documentation and GitHub"] --> Collector
  Collector --> Search["Tavily Search API · public technical queries"]
  Collector --> Review["Durable reviews · Gemini for new links"]
  Review --> Data
  Collector --> Data
  Data --> Outbox["Reviewed-event outbox · signed dispatch"]
  Outbox --> Bot["Oracle ARM · Ollama and OpenClaw"]
  Bot --> Group["Private WhatsApp group"]
  Admin["Administrator · watches and profile"] --> Web
```

The website and collector run independently. Collection continues while the team is offline; opening the site reads the stored results. PostgreSQL is the durable source of truth for the library, notes, membership, source definitions, queue and feedback.

| Component | Responsibility |
| --- | --- |
| **React + TypeScript UI** | Responsive reading, search, folders, discussion, account flows and administration |
| **Vinext + Vite on Cloudflare Workers** | Server rendering, protected API gateway, encrypted sessions and security headers |
| **Supabase Auth** | Password verification and TOTP factors; the product login uses usernames |
| **Supabase PostgreSQL** | Data, database authorization, audited mutations, queue leases and usage counters |
| **Supabase Edge Function + Cron** | Scheduled fetching, extraction, normalization, relevance and retry/deferral |
| **Tavily Search API** | Public internet discovery from saved technical queries; excerpts retain search provenance |
| **Gemini Flash Latest** | New-link public-excerpt judgments, exact evidence validation and reviewed-only suggestion admission |
| **Oracle ARM + OpenClaw + Ollama** | Fixed-group Columbus alerts and questions, local Qwen inference, durable delivery receipts and connection-aware queues |
| **GitHub Actions** | Types, policy tests, browser checks, verified build deployment and live smoke checks |

Read the [architecture](docs/ARCHITECTURE.md) for request paths, data relationships and trust boundaries, and the [design decisions](docs/DESIGN.md) for the reasoning behind them.

## Discovery and relevance

StackSignal has several complementary discovery lanes:

- **Followed projects:** poll GitHub releases and supported issue/PR endpoints. Stable releases are the default; prereleases require an administrator's opt-in.
- **Publications:** consume feeds and approved documentation pages; preserve publisher metadata and detect meaningful page changes.
- **New projects:** run administrator-editable public repository queries, alternating popularity and recency to widen the radar.
- **Team submissions:** preserve a missed link, queue supported metadata extraction, save it and optionally record helpful feedback.
- **Web search:** Tavily is active in the deployed workspace with 20 editable queries: 15 recent-week searches and five rotating exploration searches per daily sweep. It uses basic searches, capped at 24 requests daily and 800 monthly. Separate installations start disabled. See [activation and limits](docs/WEB_DISCOVERY.md). Optional [Flash Latest evaluation](docs/GEMINI_EVALUATION.md) reviews a durable public-input queue with strict rolling/day and monthly caps, on-demand batching and visible coverage counts; every suggested-feed mode admits only useful, supported AI reviews. The deployed workspace is active in Apply mode on a confirmed Free-tier Google project; keep that project on the Free tier. Separate installations require activation.

Ranking uses concrete technical terms, topic priorities, administrator interests, release signals and bounded feedback. Cards explain the match; scores express **relevance**, not truth or production readiness. There is no mandatory LLM in the default collection path. Read [how discovery and scoring work](docs/DISCOVERY.md) for the exact rules, a worked example, personalization and known limits.

The five-minute collector tick handles due queued work. Individual watches have their own intervals, and source outages or provider quotas can delay results. The feed updates inside StackSignal. Optional WhatsApp group alerts add newly discovered, first-reviewed links and followed releases through a signed outbox, OpenClaw and local Ollama. Historical links are excluded. Alerts are event-driven: a quiet interval can mean no newly approved eligible content, while Admin → Dashboard distinguishes that from delayed delivery or a disconnected listener. Columbus / קולומבוס / קולמבוס answers prefixed questions only in the StackSignal group. The current local model answers in English; Hebrew prefixes include language guidance. Quote an alert or explicitly reference the latest article for article context. See [registration](docs/WHATSAPP_REGISTRATION.md), [bot operations](docs/WHATSAPP_SETUP.md) and the [rollout checkpoint](docs/WHATSAPP_PROGRESS.md). Registration does not automatically change WhatsApp membership. See [how the feed works](docs/PRODUCT.md#the-five-feed-views).

## Guiding principles and guardrails

| Principle | What it means in this system |
| --- | --- |
| **Evidence stays visible** | Keep canonical/original URLs, source context and distinct publication/discovery/change dates. Unknown metadata stays unknown. |
| **People control relevance** | Explain ranking, bound feedback, let administrators tune discovery, and confirm dismissals/destructive actions. |
| **Private by design** | Invitation-only membership, server/database authorization, writer MFA and author-private notes. A public source repository does not grant workspace access. |
| **Public material is untrusted** | Approved-host fetching, request/size/time limits and text-only rendering. A page cannot change system instructions or execute tools. |
| **Zero-spend default** | Core collection needs no paid AI API. Provider quotas remain finite, budgets are enforced, and optional paid integrations are off. See [free-plan operations and disk I/O checks](docs/FREE_PLAN_OPERATIONS.md). |
| **Knowledge survives releases** | Preserve accounts, folders, notes and watches. Use additive migrations; keep frontend, database and collector rollouts separate. |
| **Phones are a primary interface** | Wrapping titles, a full-width phone detail pane, safe-area spacing, accessible controls and browser-engine regressions. |

**Coverage is bounded.** The hub does not guarantee discovery of every useful publication, verify benchmark claims, or fetch arbitrary submitted hosts. Private notes are access-controlled, not end-to-end encrypted. Product capacity is capped at 100 members; that cap is not a load-test certification. Read [security controls and verification limits](docs/SECURITY.md).

## Start with your role

| You are… | Start here | Then read |
| --- | --- | --- |
| **A team member** | [Join, sign in and build your reading routine](docs/ONBOARDING.md#team-members) | [Product guide](docs/PRODUCT.md) |
| **An administrator** | [Invite people and tune coverage](docs/ONBOARDING.md#administrators) | [Coverage](docs/COVERAGE.md), [security](docs/SECURITY.md) |
| **A developer** | [Get a safe local checkout](docs/ONBOARDING.md#developers) | [Architecture](docs/ARCHITECTURE.md), [development](docs/DEVELOPMENT.md), [contributing](CONTRIBUTING.md) |
| **An operator** | [Understand the existing deployment](docs/ONBOARDING.md#operators) | [Deployment and rollback](docs/DEPLOYMENT.md), [operations history](docs/OPERATIONS.md) |
| **Creating a separate installation** | [Independent setup](docs/SETUP.md) | [Security](docs/SECURITY.md), [deployment](docs/DEPLOYMENT.md) |

### Developer quick start

Use **Node.js 24** and **pnpm 11.25.0**. The checks below use synthetic data and require no production credentials.

```sh
git clone https://github.com/Idoheled/StackSignal.git
cd StackSignal
corepack enable
pnpm install --frozen-lockfile
pnpm typecheck
pnpm typecheck:collector
pnpm test
pnpm build:standalone
node scripts/verify-client-boundary.mjs
```

For browser checks on a supported developer machine or GitHub runner:

```sh
pnpm exec playwright install --with-deps chromium firefox webkit
pnpm test:browser
```

The browser suite uses intercepted synthetic API responses. Opening a build manually does not create a logged-in production session. Use [developer onboarding](docs/ONBOARDING.md#developers) for the distinction between regression checks and a separately configured integration environment.

## Delivery and maintenance

```mermaid
flowchart TD
  PR["Pull request"] --> Quality["Types, policy tests and browser checks"]
  Main["Push to main"] --> Quality
  Quality --> Gate{"Main run passes?"}
  Gate -->|Yes| Artifact["Verified artifact for this commit"]
  Gate -->|No or PR| Stop["No production deployment"]
  Artifact --> Deploy["Existing Cloudflare Worker"]
  Deploy --> Smoke["Live security smoke checks"]
```

Every eligible push to `main` deploys automatically after checks pass. A new package version is published to [GitHub Releases](https://github.com/Idoheled/StackSignal/releases) after production smoke checks succeed; see [release management](docs/RELEASES.md). Production uses the verified artifact from that run and preserves runtime configuration. Pull requests do not receive deployment credentials. A failed post-deployment smoke check requires operator review; it does not automatically roll back.

**Existing production is already configured. Do not bootstrap the administrator, reset the database or repeat the original import.** Frontend CI does not apply database migrations or deploy the collector. Follow [deployment/rollback](docs/DEPLOYMENT.md) for those separate changes.

## Find your way around the source

| Path | Responsibility |
| --- | --- |
| [`app/`](app/) | App entry, API dispatch, styles and viewport metadata |
| [`components/`](components/) | Workspace, account flows, administration and UI primitives |
| [`lib/server/`](lib/server/) | Auth gateway, authorization checks, sessions and request security |
| [`lib/`](lib/) and [`data/`](data/) | Domain types, source configuration, URL normalization and sanitized seed references |
| [`supabase/migrations/`](supabase/migrations/) | Schema, RLS, roles/MFA, invitations, queues and compatibility changes |
| [`supabase/functions/`](supabase/functions/) | Collector and shared extraction/GitHub/relevance modules |
| [`tests/`](tests/) | Security, database, knowledge, collector and responsive browser regressions |
| [`scripts/`](scripts/) | Builds, asset validation, guarded deployment and independent-setup utilities |
| [`.github/`](.github/) | CI/CD, ownership, issue/PR templates and dependency maintenance |
| [`docs/`](docs/) | Product, onboarding, architecture, design, development and operations |
| [`build/`](build/) and [`vendor/`](vendor/) | Preserved third-party integration code and notices |

## Common questions

**Does StackSignal need an AI subscription?** No. Core collection and deterministic relevance work without one. A consumer AI subscription does not provide unlimited API access; optional providers need their own configuration and bounded usage.

**Will adding a link automatically monitor its entire website?** No. A submission creates a reference and queues supported analysis. An administrator explicitly adds a watch or changes discovery queries. Arbitrary hosts never expand the fetch allowlist.

**Does “new to radar” mean newly published?** No. It means newly discovered by this workspace. Publication dates, discovery dates and detected changes are deliberately separate.

**Is the source public but the knowledge workspace private?** Yes. Login assets are public; team data requires an active invited account. The owner-only Sites fallback remains a separate publication; the team uses the Cloudflare link above.

**How should I contribute or report a security issue?** Follow [CONTRIBUTING.md](CONTRIBUTING.md) for changes and [SECURITY.md](SECURITY.md) for private vulnerability reporting. Keep credentials, confidential chats and private exports out of the repository.

---

**Next:** [Onboarding](docs/ONBOARDING.md) · [Product guide](docs/PRODUCT.md) · [Design decisions](docs/DESIGN.md) · [All documentation](docs/README.md) · [Changelog](CHANGELOG.md)

Branching: `main` is production, `dev` integrates reviewed work and `feat/*` branches isolate features. See [branch and maintenance rules](docs/BRANCHING.md).
