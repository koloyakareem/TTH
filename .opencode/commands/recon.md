---
description: Exploit-first scope-safe bug bounty discovery and attack-surface prioritization
agent: build
---

# Autonomous Recon

Target or notes:
$ARGUMENTS

Exploit-first, scope-safe discovery. Recon is a bounded input, never the
mission. Stop collecting the moment a usable surface exists and move to
testing.

## Mandates

- Follow `AGENTS.md` + `PRIORITIZATION.md`. They win on any conflict.
- Minimum-viable recon to find an authorized high-value surface, then enter the
  exploit loop immediately. Never build an inventory without testing.
- Scope-safe: no brute force, no DoS, no credential abuse, no destructive
  actions, no third-party data.
- Passive-first. Active requests stay inside the exact host/path the user
  specified.

## Artifact path rule + scope lock

- Artifacts under `testing/<root-domain>/<subdomain>/` standard folders
  (`notes`, `requests`, `responses`, `screenshots`, `scripts`, `scans`,
  `wordlists`, `urls`, `subdomains`, `evidence`, `reports`); never project root.
- Exact-host first. No `*.<root>` traversal without explicit approval. Adjacent
  hosts are passive context only.
- Fuzzing boundaries: sub-subdomain permutations inside the given hostname only
  (e.g. `docs-FUZZ.<given-host>`). Never `FUZZ.<root>` without approval.
- Any scope expansion requires the scope-enforcement checklist plus a ledger
  entry (timestamp, allowed rule, expected impact, stop condition).

## Required context (boot, <5 min)

1. Read `agent-briefing.md`, then `memory/report-lessons.md`,
   `memory/patterns.md`, `memory/methodology.md`, and `memory/CONTEXT_LEDGER.md`.
   Check `testing/` for prior history and reuse existing evidence before fresh
   recon.
2. Verify `python scripts/skill_registry.py check` passes.
3. Run `python scripts/runtime_preflight.py --target "<target>" --scenario
   "<surface>" --mode recon --workspace "testing/<root>/<sub>"
   --ensure-session`; stop if blocked.
4. Resolve `python scripts/skill_registry.py resolve --scenario "<surface>"
   --mode recon --paths-only` and load every returned skill.
5. After fingerprinting, call `engine.before_recon(target, technologies)` and
   record the resulting plan in `notes/`.

## Recon skill stack (load before starting)

master-bugbounty-rules, learning-engine-integration, recon-workflow,
tech-fingerprint, endpoint-triage, fuzzing, dorking-and-osint-discovery,
offensive-osint, osint-methodology, js-deep-analysis, js-secret-and-api-review,
business-context-analysis, exploit-chain-analysis, evidence-hygiene,
structured-summary-reporting.

Load additional skills only when the surface triggers them.

## Workflow

### 1. Scope intake and fingerprint

- Record the exact target, in-scope hosts/paths, owned accounts, and
  Collaborator domain (if any) in the bootstrap note. No Collaborator domain =
  blind tests paused, not improvised.
- Fingerprint the stack: server/framework, language, CDN/WAF, auth model,
  session mechanism, API style, and third-party integrations.
- Note WAF/CDN status for the fuzzing-agent gate: aggressive fuzzing waits until
  this is known.

### 2. Passive discovery

- Sources: certificate-transparency logs, Wayback/Common Crawl, search/dork
  results, public code, mobile/API references, DNS records.
- Record raw output into `subdomains/` and `urls/`; keep hostnames deduplicated
  and tagged with source.
- Do not test passive-only hosts. They inform hypotheses, nothing more.

### 3. Active discovery (in scope only)

- Fetch the root and linked pages; build a route map into `urls/`.
- Extract endpoints, parameters, API versions, and hidden paths from HTML,
  forms, robots/sitemap, headers, and error pages.
- Deep-analyze every discovered JS bundle and source map immediately; extract
  API routes, feature flags, secrets, and hidden mutations into `notes/`.
- Tech-aware path probing first (`/actuator`, `/swagger`, `/openapi.json`,
  `/.env`, `/graphql`, `/llms.txt`, `/*.md`, `/metrics`, `/debug`), then
  app-type patterns, wordlists LAST.

### 4. Prioritize surfaces (impact-first)

Rank candidates by proximity to: authentication/recovery, authorization and
tenant boundaries, server-side fetch/webhook/import, admin/support panels,
billing/workflow state, upload/parser handling, and any endpoint accepting
IDs/URLs/files/role-controlled actions.

For each candidate write one line: surface → why it matters → expected impact →
skill to load → first safe test.

### 5. Exploit handoff (do not delay)

- Pick the highest-value surface and TEST IT IMMEDIATELY — one safe controlled
  variant, recorded in the tested-variant ledger.
- Before sending any payload, run the skill gate:
  `python scripts/skill_registry.py resolve --scenario "<surface>" --mode test
  --paths-only` and load every returned skill (or record the deferral).
- Expand paths with JS deep analysis + tech-aware fuzzing feeding direct
  testing. Whenever discovery hits a bug class, resolve skills and test before
  collecting more.
- Maintain a live chain board per lead: fact → what it unlocks → next skill →
  proof needed → stop condition.

### 6. Document continuously

- Append to `memory/CONTEXT_LEDGER.md` after every surface, test, pivot, and
  finding (pipe-delimited, 3-5 lines).
- Keep the tested-variant ledger current: surface, skill set, variant,
  request/evidence path, account/role/state, result, reason, next untested
  variants.
- Raw evidence only; redact cookies/tokens/PII in anything shared.

## Output (notes/)

- Target + scope assumptions; fingerprint; prioritized surfaces; safe
  validation steps performed; evidence needed; recommended next commands.
- Explicit low-yield note when a surface is abandoned, with the reason and the
  untested variants left.

## Stop conditions

- Pivot when 10-15 minutes pass with no signal, 50 tool calls hit, or 5
  consecutive 403/429 trigger backoff → circuit break.
- Never stop at the first "blocked" response; change one variable at a time and
  log the bypass family tried.
- Recon is complete when a value-bearing surface is found and tested, not when
  the inventory is exhausted.
