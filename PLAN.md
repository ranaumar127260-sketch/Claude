# Building an Apollo.io-Style Sales Intelligence Platform

A build plan for a sales/marketing intelligence + engagement platform, given that
**we already own a B2B and B2C contact database of millions of records**. The data
is the hard part of this business and we already have it — so the plan is about
turning that raw data into a fast, searchable, enrichable, and *actionable*
product, then layering outreach and analytics on top.

---

## 1. What Apollo.io actually is

Apollo bundles four products that most companies buy separately:

1. **A contact/company database** — hundreds of millions of people and companies
   with emails, phones, titles, firmographics, technographics.
2. **A search & list-building engine** — fast faceted search with 50+ filters
   (title, seniority, industry, headcount, location, tech stack, funding, intent…).
3. **Data enrichment & verification** — fill in / refresh missing fields, verify
   emails, append phone numbers, sync to CRM.
4. **An engagement layer** — multichannel sequences (email, calls, LinkedIn,
   tasks), a dialer, a built-in CRM, deliverability tooling, and analytics.

Our existing database covers most of #1. The build is #2, #3, and #4, plus the
data-engineering work to make #1 *usable at speed*.

---

## 2. Our advantage and the implications

Owning the data flips the usual cost structure. Apollo spends enormously on data
acquisition (scraping, contributory networks, third-party licensing). We skip
that. But owning a raw dump of "millions of rows" is **not** the same as having a
product-grade data asset. The real work:

- **Normalization** — names, titles, companies, locations, industries all need to
  be canonicalized so filters work. "VP Sales", "V.P. of Sales", "Vice President,
  Sales" must collapse to one searchable seniority+function.
- **Deduplication & entity resolution** — the same person/company appears many
  times across B2B and B2C sources. We need a single canonical record per entity.
- **Freshness & decay** — B2B contact data decays ~2.5%/month (people change
  jobs). A static dump is worth less every day. We need a refresh pipeline.
- **Verification** — emails and phones must be validated or our deliverability and
  reputation collapse on day one.
- **Compliance** — B2C consumer data carries far heavier legal obligations than
  B2B (GDPR, CCPA/CPRA, TCPA, CAN-SPAM, DNC). This shapes the whole product.

---

## 3. Product modules (what we build)

| Module | Description | Priority |
|---|---|---|
| Data platform | Ingestion, normalization, dedup, enrichment, search index | P0 |
| People & Company search | Faceted search UI + API over the index | P0 |
| Lists & saved searches | Save, tag, segment, export contacts | P0 |
| Enrichment API | Bulk + single-record enrichment, CSV upload match | P0 |
| Email verification | Syntax, MX, SMTP, catch-all, role/disposable detection | P0 |
| Credits & billing | Metered access, plan tiers, usage limits | P0 |
| Sequences / engagement | Multistep email + task automation | P1 |
| Email sending & deliverability | Mailbox connect, warmup, sending infra | P1 |
| Chrome extension | Enrich/prospect on LinkedIn & company sites | P1 |
| Built-in CRM | Contacts, accounts, deals, activity timeline | P1 |
| Dialer / calls | Click-to-call, call logging (Twilio) | P2 |
| Intent & signals | Job changes, funding, hiring, web intent | P2 |
| Analytics & reporting | Sequence performance, deliverability, team metrics | P2 |
| Integrations | Salesforce, HubSpot, Zapier, webhooks | P2 |

P0 = MVP. P1 = the engagement layer that makes it "Apollo". P2 = differentiation.

---

## 4. System architecture

```
                         ┌─────────────────────────────────────────┐
                         │              Web App (React)             │
                         │   Search · Lists · Sequences · CRM · Admin│
                         └───────────────┬─────────────────────────┘
                                         │  REST/GraphQL + WebSockets
                         ┌───────────────▼─────────────────────────┐
                         │              API Gateway / BFF            │
                         │      auth · rate limit · credit metering  │
                         └──┬─────────┬──────────┬──────────┬───────┘
                            │         │          │          │
              ┌─────────────▼──┐ ┌────▼─────┐ ┌──▼───────┐ ┌▼──────────────┐
              │ Search Service │ │Enrichment│ │Engagement│ │  CRM / Lists  │
              │ (OpenSearch)   │ │ Service  │ │  Engine  │ │   Service     │
              └───────┬────────┘ └────┬─────┘ └────┬─────┘ └──────┬────────┘
                      │               │            │              │
        ┌─────────────▼───────────────▼────────────▼──────────────▼─────────┐
        │   Postgres (system of record)  ·  OpenSearch (search index)        │
        │   Redis (cache/queues)  ·  S3/object store (raw data, exports)     │
        │   Kafka/SQS (event bus)  ·  ClickHouse (analytics/events)          │
        └────────────────────────────────────────────────────────────────────┘
                      ▲
        ┌─────────────┴───────────────────────────────────────────┐
        │  Offline Data Pipeline (batch + streaming)                │
        │  ingest → normalize → entity-resolve/dedup → verify →     │
        │  enrich → index → refresh                                  │
        └───────────────────────────────────────────────────────────┘
```

### Recommended stack

- **Backend:** Python (FastAPI) or Node/TypeScript (NestJS). Python is the better
  pick because the data pipeline, ML dedup, and enrichment work all live in the
  Python ecosystem — one language across services.
- **Search:** **OpenSearch / Elasticsearch.** This is the single most important
  infrastructure choice. Faceted, multi-filter, sub-200ms search over tens of
  millions of records is exactly what it's built for. Postgres full-text search
  will not scale to Apollo-style filtering.
- **System of record:** **PostgreSQL** for canonical entities, accounts, users,
  billing, CRM data. Source of truth; OpenSearch is a derived view.
- **Cache / queues:** **Redis** (sessions, rate limits, hot lookups) + a real
  queue (**SQS** or **Kafka**) for async enrichment, verification, sending.
- **Analytics events:** **ClickHouse** for high-volume event data (email opens,
  clicks, sequence steps) — cheap and fast for time-series aggregation.
- **Object storage:** **S3** for raw imports, CSV exports, backups.
- **Frontend:** React + TypeScript, TanStack Query, a component library
  (shadcn/ui or MUI). Virtualized tables (react-virtual) for large result sets.
- **Infra:** Containers on Kubernetes (EKS/GKE) or ECS. Terraform for IaC.

---

## 5. The data platform (the core of the business)

This is where most of the engineering effort goes. Pipeline stages:

### 5.1 Ingestion
- Load the existing millions of records into S3 (raw, immutable) and a staging
  Postgres schema.
- Build connectors for ongoing sources (additional dumps, partner feeds, the
  Chrome extension's contributory data later).
- Track **provenance** on every field: where it came from, when, confidence. This
  matters for compliance and for resolving conflicts during dedup.

### 5.2 Normalization
- **Names:** split/clean first/last, handle unicode, titles.
- **Job titles → (seniority, function):** map free text to a controlled taxonomy
  (e.g. seniority ∈ {C-level, VP, Director, Manager, Senior, Entry}; function ∈
  {Sales, Marketing, Engineering, Finance…}). Start with a curated dictionary +
  rules, improve with a classifier later.
- **Companies → canonical company entity:** match on domain first, then name +
  location fuzzy match. Domain is the strongest key.
- **Locations:** geocode to country / state / city / metro; store normalized + raw.
- **Industries:** map to a standard taxonomy (e.g. a NAICS/SIC-style or LinkedIn-
  style industry list).

### 5.3 Entity resolution & deduplication
- Goal: one canonical Person and one canonical Company per real-world entity.
- **Blocking** to avoid O(n²): group candidate matches by cheap keys (email,
  domain, normalized name+company, phone) before pairwise comparison.
- **Matching:** deterministic on strong keys (email, LinkedIn URL); probabilistic
  (fuzzy name/company/location) for the rest. A library like `dedupe` or
  `recordlinkage`, or Splink for scale.
- **Survivorship rules:** when merging duplicates, pick the best value per field
  by source confidence + recency. Keep a merge log so merges are reversible.

### 5.4 Verification
- **Emails:** syntax → MX record → SMTP probe → catch-all detection → flag
  role-based (info@, sales@) and disposable domains. Store a status: valid /
  risky / invalid / catch-all / unknown. Use a provider (ZeroBounce, NeverBounce,
  Kickbox) initially, build in-house later to control cost.
- **Phones:** format/validate (libphonenumber), line-type lookup (mobile vs
  landline — critical for TCPA/DNC), carrier lookup.

### 5.5 Indexing
- Project canonical entities into OpenSearch with all filterable/searchable
  fields. Use an outbox/CDC pattern (e.g. Debezium or transactional outbox) so
  Postgres writes reliably propagate to the index — never dual-write directly.

### 5.6 Refresh & decay management
- Re-verify emails on a rolling schedule (e.g. before they're served/exported).
- Detect **job changes** (a person's company/title changed) — both a data-quality
  fix and a *sellable intent signal*.
- Track per-record "last verified" and surface freshness in the UI.

---

## 6. Search engine design

This is the feature users touch most; it must feel instant.

- **Index model:** one document per person, denormalized with their company's
  firmographics embedded (headcount, industry, revenue, tech, funding) so a single
  query can filter on both person and company attributes without joins.
- **Filters (facets):** title/seniority/function, company headcount, revenue,
  industry, location (person & HQ), technologies used, funding stage/amount,
  founded year, email status, has-phone, recently changed jobs, etc. Each is an
  OpenSearch `terms`/`range` aggregation so the UI can show live counts.
- **Performance:** keep the hot index on SSD-backed nodes; cache common facet
  queries in Redis; paginate with `search_after` (not deep `from/size`).
- **Result gating:** show that N results exist, but reveal contact info
  (email/phone) only on **reveal/export**, which consumes credits. This is the
  Apollo monetization mechanic and must be enforced server-side.
- **Saved searches:** persist filter sets; optionally re-run on a schedule and
  alert on new matches (a retention hook).

---

## 7. Enrichment & APIs

Two flows, both metered by credits:

- **Single-record enrichment:** given an email / domain / name+company, return the
  canonical record. Powers the CRM and Chrome extension.
- **Bulk enrichment / CSV match:** user uploads a list; we match each row to a
  canonical entity (using the same entity-resolution logic) and append fields.
- **Public REST API** with API keys, rate limits, and credit accounting so other
  tools can integrate — this becomes a revenue line on its own.

---

## 8. Engagement / sequencing engine (the "Apollo" layer)

- **Sequences:** ordered steps with delays — automated emails, manual email,
  call task, LinkedIn task, generic to-do. Per-contact state machine advancing on
  a scheduler.
- **Personalization:** merge fields ({{first_name}}, {{company}}), conditional
  branches, A/B step variants.
- **Reply & event handling:** detect replies/opens/clicks/bounces; auto-pause a
  contact on reply or bounce. Track everything as events in ClickHouse.
- **Scheduler:** a durable job runner (Temporal is ideal for these long-running,
  reliable workflows; otherwise Celery/Sidekiq + cron).

### Deliverability infrastructure (make-or-break)
- **Mailbox connection:** OAuth into Gmail/Outlook so mail sends from the user's
  real mailbox (best deliverability) — plus optional dedicated sending domains.
- **Sending limits & throttling:** per-mailbox daily caps, ramp schedules,
  jitter, time-zone-aware send windows.
- **Domain auth:** enforce SPF, DKIM, DMARC on connected/sending domains.
- **Warmup:** gradually increase volume on new mailboxes.
- **Reputation monitoring:** bounce/spam-rate dashboards; auto-throttle on
  degradation. If deliverability is bad, the whole engagement product is worthless.

---

## 9. Chrome extension

- Detects a LinkedIn profile or company website → calls enrichment API → shows
  the contact's verified email/phone and a "save to list / add to sequence" CTA.
- This is also Apollo's contributory data flywheel (it observes profiles users
  browse). Be deliberate and compliant about any data collection here.

---

## 10. Intent data & signals (differentiation)

- **First-party derived signals (free for us):** job changes, new hires at target
  accounts, promotions — derived from our own refresh pipeline.
- **Firmographic events:** funding rounds, headcount growth, new tech adoption.
- **Third-party web intent:** licensed from a vendor (Bombora et al.) if/when
  budget allows.
- Surface these as alerts and as search filters ("companies that raised in the
  last 90 days", "contacts who changed jobs in the last 30 days").

---

## 11. Compliance & legal (do not skip — especially for B2C)

This is the highest-risk area and must be designed in, not bolted on.

- **GDPR / UK GDPR (EU/UK contacts):** lawful basis for processing, data-subject
  access & deletion requests, the right to object. B2B has some legitimate-
  interest latitude; **B2C consumer data is far more restricted.**
- **CCPA / CPRA (California):** disclosure, opt-out of "sale/sharing", deletion.
- **CAN-SPAM (US email):** accurate headers, physical address, working unsubscribe
  honored promptly. Suppression lists must be airtight.
- **TCPA + DNC (US calls/SMS):** consent rules for calling/texting, scrub against
  Do-Not-Call registries. Line-type (mobile vs landline) detection matters here.
- **CASL (Canada):** consent-based; stricter than CAN-SPAM.
- **Architecture implications:**
  - Global **suppression / DNC / opt-out service** checked before any send or
    contact reveal.
  - **Provenance + consent metadata** on every record.
  - **Data-subject-request workflow** (find, export, delete across all stores).
  - **Regional data residency** if serving EU customers.
  - Clear separation and stricter handling of **B2C consumer PII** vs B2B.
- **Get a privacy lawyer involved before launch.** The B2C side is where the
  serious liability lives.

---

## 12. Monetization

- **Credit-based metering:** reveals, enrichments, verifications, exports each
  consume credits. Enforce server-side; never trust the client.
- **Plan tiers:** Free (limited credits, capped exports) → Basic → Pro →
  Org/Enterprise (API access, integrations, SSO, higher limits, dedicated support).
- **Add-ons:** dialer minutes, extra sending mailboxes, API volume.
- Billing via Stripe; usage events aggregated from the event bus.

---

## 13. Scaling & cost notes

- **Search is the cost center.** Tens of millions of docs with heavy faceting
  needs well-sized OpenSearch nodes (RAM-bound). Budget for this early.
- **Verification at scale** is expensive via third parties — bring it in-house
  after MVP.
- **Sending infra** cost scales with volume; mailbox-based sending pushes some of
  that to users' own providers.
- Keep Postgres as source of truth and rebuild the index from it — never let the
  index be the only copy of anything.

---

## 14. Phased roadmap

### Phase 0 — Data foundation (weeks 1–8)
Ingest the existing DB → normalize → dedup/entity-resolve → verify a first batch →
index into OpenSearch. **Deliverable:** a clean, deduped, searchable canonical
dataset. Nothing else matters until this is solid.

### Phase 1 — Search MVP (weeks 6–14, overlaps)
People/company faceted search UI + API, lists/saved searches, credit-gated
reveals & CSV export, auth, billing skeleton. **Deliverable:** a usable
prospecting tool people would pay for.

### Phase 2 — Enrichment (weeks 12–18)
Single + bulk enrichment, CSV upload-and-match, public API with keys & metering,
email verification productized. **Deliverable:** "data as a service".

### Phase 3 — Engagement (weeks 16–28)
Mailbox connect, sequences, scheduler, deliverability tooling, reply/event
tracking, basic CRM. **Deliverable:** the full Apollo-style loop.

### Phase 4 — Differentiation (ongoing)
Chrome extension, dialer, intent/signals, advanced analytics, Salesforce/HubSpot
integrations, SSO/enterprise.

---

## 15. Build vs buy (move fast on MVP)

| Need | Buy first | Build later |
|---|---|---|
| Email verification | ZeroBounce/NeverBounce API | In-house verifier |
| Email sending | Mailbox OAuth + a relay (Postmark/SES) | Dedicated infra |
| Dialer | Twilio | — (keep Twilio) |
| Workflow engine | Temporal Cloud | Self-host Temporal |
| Search | OpenSearch (managed) | Self-host to cut cost |
| Auth | Auth0/Clerk | In-house |
| Billing | Stripe | — |

---

## 16. Top risks

1. **Data quality** — a dirty, undeduped, unverified DB makes the product feel
   broken. Phase 0 is non-negotiable.
2. **Compliance, especially B2C** — the biggest legal exposure. Design suppression,
   consent, and deletion in from day one; get counsel.
3. **Deliverability** — bad sending reputation kills the engagement product.
4. **Data decay** — without a refresh pipeline the asset rots ~30%/year.
5. **Search cost/performance** — size and budget OpenSearch deliberately.

---

## Immediate next steps

1. Profile the existing dataset: row counts, field coverage, source breakdown,
   B2B vs B2C split, % with email/phone, obvious duplication rate.
2. Stand up Postgres + OpenSearch + S3 and load a sample (1–5M rows) end-to-end
   through normalize → dedup → index to validate the pipeline and search latency.
3. Engage a privacy lawyer on the B2C compliance posture before any outreach
   features are built.
4. Decide hosted vs self-hosted for OpenSearch and the workflow engine based on
   the data profiling results.
