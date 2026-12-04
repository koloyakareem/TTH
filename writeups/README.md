# Writeups

Raw capture, processed reports, metadata, and external feeds.

| Path | Purpose |
|------|---------|
| `raw/` | unprocessed captures, scan dumps, notes-to-be |
| `raw/<source>/` | per-source write-ups (`<topic>_<hash8>.md`); one folder per entry in `sources.json` |
| `processed/` | final writeups (one per finding: `<slug>.md`) |
| `metadata/` | machine-readable finding records (`<finding-id>.json`) |
| `feeds/` | external feeds pulled by `scripts/fetch.sh` |
| `sources.json` | **mandatory source registry** — every `/TapToUpdate` run must cover every `"required": true` source |

## Mandatory sources (`sources.json`)

Every `/TapToUpdate` run MUST cover every required source. Minimum set:
`github`, `hackerone`, `medium`, `yeswehack`, `bugboard`, `projectzero`,
`vickieli`, `nahamsec`, `cobalt`, `cloudflare`.

- A source with configured `feeds` is fetched by `scripts/fetch.sh` into
  `writeups/raw/<source>/`.
- A source with no feed configured MUST still be covered via web discovery and
  its outcome recorded (`fetched` / `skipped` / `errors` / `unconfigured`).
- Never silently skip a required source. Never fabricate URLs.
- Filenames are `[topic]_[hash8].md` (content hash) so re-runs are idempotent.

## Metadata schema (`metadata/<finding-id>.json`)

```json
{
  "finding_id": "f-abc123def456",
  "target": "example.com",
  "vuln_class": "xss",
  "title": "...",
  "severity": "high",
  "confidence": 0.9,
  "verdict": "CONFIRMED",
  "priority": "P2",
  "evidence": "testing/example.com/www/evidence/...",
  "signals": {"reflection": true},
  "reason": "...",
  "reviewer": "..."
}
```

`verdict` ∈ {CONFIRMED, FALSE_POSITIVE, UNVERIFIED}. Only CONFIRMED records are
ingested by `scripts/learn.sh`.