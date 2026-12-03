---
description: Full intelligence update - fetch, process, index, and learn from write-ups
agent: build
---

# Autonomous Intelligence Update

Target or notes:
$ARGUMENTS

Full intelligence pipeline: fetch -> process -> index -> learn -> briefing.
Safe, idempotent, re-runnable. **Every run MUST cover every required source.**

## Mandates

- Read `agent-briefing.md`; load master rules + learning-engine hooks.
- Verify `python scripts/skill_registry.py check` passes.
- Run `python scripts/runtime_preflight.py --mode update --ensure-session`
  (no target needed; stop if blocked).
- Resolve `python scripts/skill_registry.py resolve --scenario
  "write-up intelligence update" --mode update --paths-only`; load every
  returned skill.

## Source coverage (MANDATORY every run)

- Read `writeups/sources.json`. Every source with `"required": true` MUST be
  covered on every run. The minimum required set:
  `github`, `hackerone`, `medium`, `yeswehack`, `bugboard`, `projectzero`,
  `vickieli`, `nahamsec`, `cobalt`, `cloudflare`.
- For each required source:
  - If it has configured `feeds`, fetch them (the script does this) into
    `writeups/raw/<source>/<topic>_<hash8>.md`.
  - If it has no feed configured, perform web discovery for that source with
    the available fetch/search tools and save every new write-up into
    `writeups/raw/<source>/<topic>_<hash8>.md`.
  - NEVER silently skip a required source. NEVER fabricate URLs.
  - Record the outcome per source: `fetched` / `skipped` (duplicate) /
    `errors` / `unconfigured` (discovery attempted, none saved).
- New write-ups discovered during hunts also go to `writeups/raw/<source>/`
  first.

## Pipeline (run `scripts/update.sh` or equivalent autonomously)

1. **a. fetch** — cover every required source in `writeups/sources.json` into
   `writeups/raw/<source>/` (see Source coverage above). Save as
   `writeups/raw/[source]/[topic]_[hash8].md`; identical content is skipped so
   re-runs are idempotent.
2. **b. process** — raw -> structured files under `writeups/processed/` with
   triple-layer dedup: exact URL, normalized title, content hash
   (SHA256 of first 300 chars).
3. **c. index** — rebuild `writeups/index.md` as a TABLE: Title, Vuln Type,
   Target, Source.
4. **d. learn** — extract lessons into `memory/report-lessons.md`.
5. **e. update** `memory/methodology.md` and `memory/patterns.md`.
6. **f. generate/refresh** `memory/targets/<vuln>.md` checklists ONLY for
   vulnerability types appearing 3+ times.
7. **g. briefing** — update timestamp + knowledge count in
   `agent-briefing.md`. Static sections PRESERVED, never overwritten.

## After the pipeline

1. Run the learning-engine audit in report-only mode:
   `python learning_engine/scripts/audit_learning_engine.py --report-only`
   (if present).
2. Re-read `agent-briefing.md`.
3. Record the update summary in the session `notes/`.

## Output (session notes)

- Fetch status + sources queried (all required sources with per-source
  outcome); per-source new write-ups; processing status (new/skipped/errors);
  index total; memory files updated; top categories; briefing timestamp
  confirmation.
