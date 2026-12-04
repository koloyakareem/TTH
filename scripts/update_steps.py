#!/usr/bin/env python3
"""update_steps.py — the real, testable learning pipeline.

Steps (each idempotent, safe to re-run, offline-capable):

  fetch    cover every required source in writeups/sources.json, saving feeds
           under writeups/raw/<source>/ (offline/sample mode: seed local sample
           corpus, never network)
  process  convert writeups/raw/*.md -> structured entries in writeups/processed/
           (also parses testing/<root>/<sub>/requests/*.txt -> notes/, legacy)
  index    rebuild writeups/index.md from writeups/processed/
           (also refreshes per-target testing/*/index.md, legacy)
  learn    ingest CONFIRMED metadata -> learning engine -> distill ->
           regenerate memory/report-lessons.md, refresh memory/patterns.md and
           memory/methodology.md, and REGENERATE agent-briefing.md
           (header date, knowledge-base count from index.md, biases from lessons)
  all      fetch -> process -> index -> learn

CLI:  python scripts/update_steps.py <step> [--offline] [--root DIR]
      python scripts/update_steps.py all [--offline] [--root DIR]

Functions accept an explicit `root` so tests run against temporary workspaces.
No step requires network access except `fetch` in online mode (FETCH_FEEDS).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SAMPLE_FEEDS_DIR = "writeups/feeds/sample"
SOURCES_PATH = "writeups/sources.json"
RAW_DIR = "writeups/raw"
MAX_FEED_ENTRIES = 15
USER_AGENT = "opencode-update-pipeline/1.0 (+https://opencode.ai)"
PROCESSED_DIR = "writeups/processed"
METADATA_DIR = "writeups/metadata"
INDEX_PATH = "writeups/index.md"
LESSONS_PATH = "memory/report-lessons.md"
PATTERNS_PATH = "memory/patterns.md"
METHODOLOGY_PATH = "memory/methodology.md"
BRIEFING_PATH = "agent-briefing.md"

PROCESSED_FIELDS = [
    "title", "source", "date", "entry point", "precondition", "trust boundary",
    "bypass", "proof method", "fp trap", "chain opportunity", "tags",
]

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# fetch
# ---------------------------------------------------------------------------

def _load_sources(root: Path) -> list[dict]:
    path = root / SOURCES_PATH
    if not path.exists():
        return []
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    sources = doc.get("sources", []) if isinstance(doc, dict) else []
    return [s for s in sources if isinstance(s, dict) and s.get("name")]


def _feed_urls(source: dict) -> list[str]:
    feeds = source.get("feeds")
    if isinstance(feeds, str):
        feeds = [feeds]
    if not isinstance(feeds, list):
        feeds = []
    urls = [str(u).strip() for u in feeds if str(u).strip()]
    feed = source.get("feed")
    if feed and str(feed).strip():
        urls.append(str(feed).strip())
    return urls


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "index"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _node_text(node) -> str:
    return " ".join("".join(node.itertext()).split())


def _child(node, names: set[str]):
    for c in list(node):
        if _local(c.tag) in names:
            return c
    return None


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return " ".join(html.unescape(text).split())


def _parse_date(text: str) -> str:
    value = (text or "").strip()
    if not value:
        return _now()
    try:
        return parsedate_to_datetime(value).strftime("%Y-%m-%d")
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError:
        return _now()


def _parse_feed(data: bytes) -> list[dict]:
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    nodes = [n for n in root.iter() if _local(n.tag) in ("item", "entry")]
    entries: list[dict] = []
    for node in nodes[:MAX_FEED_ENTRIES]:
        title_node = _child(node, {"title"})
        title = _node_text(title_node) if title_node is not None else ""
        link_node = _child(node, {"link"})
        link = ""
        if link_node is not None:
            link = link_node.get("href") or _node_text(link_node)
        if not link:
            for c in node.iter():
                if _local(c.tag) == "link" and c.get("href"):
                    link = c.get("href")
                    break
        date_node = _child(node, {"pubdate", "published", "updated", "date"})
        date = _parse_date(_node_text(date_node) if date_node is not None else "")
        summary_node = _child(node, {"description", "summary", "content"})
        summary = _strip_html(_node_text(summary_node) if summary_node is not None else "")
        if not title and not link:
            continue
        entries.append({"title": title or link, "link": link.strip(),
                        "date": date, "summary": summary[:800]})
    return entries


VULN_KEYWORDS = [
    ("sql_injection", ("sql injection", "sqli", "sqlmap")),
    ("ssrf", ("ssrf", "server-side request")),
    ("xss", ("xss", "cross-site scripting", "cross site scripting")),
    ("auth_bypass", ("auth bypass", "authentication bypass", "login bypass")),
    ("default_credentials", ("default credential", "weak password", "weak credential")),
    ("jwt", ("jwt", "json web token")),
    ("rce", ("rce", "remote code execution", "command injection")),
    ("csrf", ("csrf", "cross-site request forgery")),
    ("xxe", ("xxe", "xml external entity")),
    ("path_traversal", ("path traversal", "directory traversal")),
    ("open_redirect", ("open redirect",)),
    ("request_smuggling", ("request smuggling",)),
    ("prototype_pollution", ("prototype pollution",)),
    ("deserialization", ("deserializ", "deserialisation")),
    ("race_condition", ("race condition",)),
    ("subdomain_takeover", ("subdomain takeover",)),
    ("graphql", ("graphql",)),
    ("info_disclosure", ("information disclosure", "data leak", "sensitive data")),
    ("access_control", ("broken access control", "authorization bypass",
                        "privilege escalation")),
    ("idor", ("idor", "insecure direct object")),
]


def _infer_vuln(*texts: str) -> str:
    hay = " ".join(texts).lower()
    for vuln, keys in VULN_KEYWORDS:
        if any(k in hay for k in keys):
            return vuln
    return "security"


def _entry_markdown(source: str, entry: dict) -> str:
    title = json.dumps(entry["title"], ensure_ascii=False)
    link = json.dumps(entry["link"], ensure_ascii=False)
    body = entry.get("summary") or "See source link."
    vuln = _infer_vuln(entry["title"], entry.get("summary", ""))
    return (
        "---\n"
        f"title: {title}\n"
        f"source: {json.dumps(source)}\n"
        f"date: {entry['date']}\n"
        f"url: {link}\n"
        f"tags: [{vuln}, {source}]\n"
        "---\n\n"
        f"# {entry['title']}\n\n"
        f"URL: {entry['link']}\n\n"
        f"{body}\n"
    )


def _save_feed(raw: Path, source: str, url: str) -> dict:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
            data = resp.read()
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch] warning: failed {url} ({exc}); continuing")
        return {"fetched": 0, "skipped": 0, "errors": 1}

    entries = _parse_feed(data)
    if not entries:
        stem = Path(urlparse(url).path.rstrip("/")).stem or "feed"
        digest = hashlib.sha256(data).hexdigest()[:8]
        dst = raw / source / f"{_slug(stem)}_{digest}.md"
        if dst.exists():
            return {"fetched": 0, "skipped": 1, "errors": 0}
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        return {"fetched": 1, "skipped": 0, "errors": 0}

    result = {"fetched": 0, "skipped": 0, "errors": 0}
    for entry in entries:
        digest = hashlib.sha256(
            (entry["title"] + entry["link"]).encode("utf-8")).hexdigest()[:8]
        dst = raw / source / f"{_slug(entry['title'])[:80]}_{digest}.md"
        if dst.exists():
            result["skipped"] += 1
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(_entry_markdown(source, entry), encoding="utf-8")
        result["fetched"] += 1
    return result


def step_fetch(root: Path, offline: bool = False) -> dict:
    """Pull write-ups into writeups/raw/. Idempotent: skips existing names.

    Online mode covers every source in writeups/sources.json (feeds saved under
    writeups/raw/<source>/<topic>_<hash>.md) plus any legacy FETCH_FEEDS URLs.
    Sources without a configured feed are reported as unconfigured, never
    silently skipped.
    """
    raw = root / RAW_DIR
    raw.mkdir(parents=True, exist_ok=True)
    sample = root / SAMPLE_FEEDS_DIR
    copied = 0

    if offline:
        if sample.is_dir():
            for src in sorted(sample.glob("*.md")):
                dst = raw / src.name
                if not dst.exists():
                    shutil.copy2(src, dst)
                    copied += 1
        return {"mode": "offline/sample", "copied": copied, "fetched": [],
                "sources_covered": 0, "per_source": {}}

    sources = _load_sources(root)
    fetched: list[str] = []
    per_source: dict[str, dict] = {}
    for source in sources:
        name = str(source["name"])
        urls = _feed_urls(source)
        status = {"feeds": len(urls), "fetched": 0, "skipped": 0,
                  "errors": 0, "unconfigured": 0}
        if not urls:
            status["unconfigured"] = 1
        for url in urls:
            result = _save_feed(raw, name, url)
            status["fetched"] += result["fetched"]
            status["skipped"] += result["skipped"]
            status["errors"] += result["errors"]
            if result["fetched"]:
                fetched.append(url)
        per_source[name] = status

    feeds = os.environ.get("FETCH_FEEDS", "").split()
    for url in feeds:
        name = Path(url.rstrip("/")).name or f"feed-{len(fetched)}.md"
        dst = raw / name
        if dst.exists():
            continue
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310
                data = resp.read()
            dst.write_bytes(data)
            fetched.append(url)
        except Exception as exc:  # noqa: BLE001
            print(f"[fetch] warning: failed {url} ({exc}); continuing")

    if sources:
        mode = "sources"
    elif feeds:
        mode = "online"
    else:
        mode = "no feeds configured"
    return {"mode": mode, "copied": copied, "fetched": fetched,
            "sources_covered": len(per_source), "per_source": per_source}


# ---------------------------------------------------------------------------
# process
# ---------------------------------------------------------------------------

def _parse_frontmatter(text: str) -> tuple[dict, str]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    fm: dict = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fm[key.strip().lower()] = value.strip().strip('"').strip("'")
    tags = fm.get("tags", "")
    if isinstance(tags, str):
        fm["tags"] = [t.strip() for t in tags.strip("[]").split(",") if t.strip()]
    return fm, text[m.end():]


def _derive(fm: dict, body: str, path: Path) -> dict:
    title = fm.get("title") or (re.match(r"^#\s+(.+)$", body, re.M) or [None, path.stem])[1]
    date = fm.get("date") or _now()
    return {
        "title": title,
        "source": fm.get("source", "local"),
        "date": date,
        "entry point": fm.get("entry point", "see body"),
        "precondition": fm.get("precondition", "see body"),
        "trust boundary": fm.get("trust boundary", "see body"),
        "bypass": fm.get("bypass", "see body"),
        "proof method": fm.get("proof method", "see body"),
        "fp trap": fm.get("fp trap", "see body"),
        "chain opportunity": fm.get("chain opportunity", "see body"),
        "tags": fm.get("tags", []),
    }


def _processed_entry(entry: dict) -> str:
    lines = [f"# {entry['title']}", "", f"- source: `{entry['source']}`", f"- date: {entry['date']}", ""]
    for field in PROCESSED_FIELDS:
        if field == "title":
            continue
        value = entry.get(field, "—")
        if field == "tags":
            value = ", ".join(entry.get("tags", [])) or "—"
        lines.append(f"**{field}:** {value}")
    lines += ["", "---"]
    return "\n".join(lines) + "\n"


def _raw_markdown(raw: Path) -> list[Path]:
    return sorted(p for p in raw.rglob("*.md") if p.is_file())


def _raw_slug(raw: Path, src: Path) -> str:
    rel = src.relative_to(raw)
    return _slug(src.stem if len(rel.parts) == 1 else "__".join(rel.with_suffix("").parts))


def step_process(root: Path) -> dict:
    """writeups/raw/**/*.md -> writeups/processed/. Triple-layer dedup.

    Dedup keys: exact URL, normalized title, SHA256 of the first 300 chars.
    Source subdirectories (raw/<source>/) are processed recursively; their
    processed slug is prefixed with the source to avoid collisions.
    """
    raw = root / RAW_DIR
    processed = root / PROCESSED_DIR
    raw.mkdir(parents=True, exist_ok=True)
    processed.mkdir(parents=True, exist_ok=True)

    written = 0
    skipped = 0
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    seen_hashes: set[str] = set()
    for src in _raw_markdown(raw):
        slug = _raw_slug(raw, src)
        dst = processed / f"{slug}.md"
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            continue
        text = src.read_text(encoding="utf-8")
        fm, body = _parse_frontmatter(text)
        entry = _derive(fm, body, src)
        url = str(fm.get("url") or fm.get("source_url") or "").strip()
        norm_title = re.sub(r"\s+", " ", str(entry["title"]).strip().lower())
        content_hash = hashlib.sha256(text[:300].encode("utf-8")).hexdigest()
        if ((url and url in seen_urls) or norm_title in seen_titles
                or content_hash in seen_hashes):
            skipped += 1
            continue
        if url:
            seen_urls.add(url)
        seen_titles.add(norm_title)
        seen_hashes.add(content_hash)
        dst.write_text(_processed_entry(entry), encoding="utf-8")
        written += 1

    # Legacy: testing/<root>/<sub>/requests/*.txt -> notes/*.md (read-only over evidence).
    parsed_legacy = 0
    for req in sorted((root / "testing").glob("*/*/requests/*.txt")):
        sub = req.parent.parent
        out = sub / "notes" / f"{req.stem}.md"
        if out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            f"# Parsed request: {req.stem}\n\nSource: `{req}`\n\n## Raw\n```http\n"
            f"{req.read_text(encoding='utf-8')}\n```\n",
            encoding="utf-8",
        )
        parsed_legacy += 1
    return {"written": written, "skipped": skipped, "legacy_parsed": parsed_legacy}


# ---------------------------------------------------------------------------
# index
# ---------------------------------------------------------------------------

def step_index(root: Path) -> dict:
    """Rebuild writeups/index.md from processed/. Idempotent by construction."""
    processed = root / PROCESSED_DIR
    processed.mkdir(parents=True, exist_ok=True)

    entries: list[dict] = []
    for f in sorted(processed.glob("*.md")):
        text = f.read_text(encoding="utf-8")
        title = (re.match(r"^#\s+(.+)$", text, re.M) or [None, f.stem])[1].strip()
        date = (re.search(r"^- date: (.+)$", text, re.M) or [None, "—"])[1].strip()
        tags = (re.search(r"^\*\*tags:\*\* (.+)$", text, re.M) or [None, "—"])[1].strip()
        source = (re.search(r"^- source: `(.+)`$", text, re.M) or [None, "—"])[1].strip()
        target = (re.search(r"^\*\*target:\*\* (.+)$", text, re.M) or [None, "—"])[1].strip()
        vuln = tags.split(",")[0].strip() if tags and tags != "—" else "—"
        entries.append({"slug": f.stem, "title": title, "date": date, "tags": tags,
                        "source": source, "target": target, "vuln": vuln})

    lines = [
        "# Writeups Index",
        "",
        f"> AUTO-GENERATED by scripts/update_steps.py (step index). Count: {len(entries)}.",
        "",
        f"- **Knowledge base:** {len(entries)} processed write-ups",
        "",
        "| # | Slug | Title | Vuln Type | Target | Source | Date | Tags |",
        "|---|------|-------|-----------|--------|--------|------|------|",
    ]
    for i, e in enumerate(entries, 1):
        lines.append(f"| {i} | `{e['slug']}` | {e['title']} | {e['vuln']} | "
                     f"{e['target']} | {e['source']} | {e['date']} | {e['tags']} |")
    lines.append("")
    (root / INDEX_PATH).write_text("\n".join(lines), encoding="utf-8")

    # Legacy: per-target testing/*/index.md refresh.
    targets = 0
    for target in sorted((root / "testing").glob("*/")):
        if not target.is_dir():
            continue
        idx = [f"# Index: {target.name}", ""]
        for sub in sorted(target.glob("*/")):
            if not sub.is_dir():
                continue
            idx.append(f"## {sub.name}")
            for kind in ("notes", "requests", "responses", "screenshots", "scripts",
                         "scans", "urls", "subdomains", "evidence", "reports"):
                d = sub / kind
                if d.is_dir():
                    n = len(list(d.glob("*")))
                    idx.append(f"- {kind}/: {n} files")
            for kind in ("urls", "subdomains"):
                lst = sub / f"{kind}.txt"
                if lst.exists():
                    idx.append(f"- {kind}.txt: {len(lst.read_text(encoding='utf-8').splitlines())} entries")
            idx.append("")
        (target / "index.md").write_text("\n".join(idx), encoding="utf-8")
        targets += 1
    return {"indexed": len(entries), "targets_refreshed": targets}


def _knowledge_base_count(root: Path) -> int:
    text = (root / INDEX_PATH).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Knowledge base:\*\* (\d+) processed", text)
    return int(m.group(1)) if m else 0


# ---------------------------------------------------------------------------
# learn
# ---------------------------------------------------------------------------

def step_learn(root: Path) -> dict:
    """Ingest metadata -> distill -> memory files -> regenerate agent-briefing.md."""
    from learning_engine import engine  # noqa: PLC0415

    eng = engine.LearningEngine(root=root)
    eng.init_db()

    meta_dir = root / METADATA_DIR
    ingested = 0
    triaged = 0
    if meta_dir.is_dir():
        for f in sorted(meta_dir.glob("*.json")):
            doc = json.loads(f.read_text(encoding="utf-8"))
            if doc.get("verdict") == "CONFIRMED":
                if eng.record_finding(
                    target=doc.get("target", "unknown"),
                    vuln_class=doc.get("vuln_class", "unknown"),
                    title=doc.get("title", f.stem),
                    severity=doc.get("severity", "medium"),
                    confidence=float(doc.get("confidence", 0.8)),
                    evidence=doc.get("evidence"),
                    signals=doc.get("signals"),
                    source="writeups/metadata/" + f.name,
                    finding_id=doc.get("finding_id"),
                ).get("status") == "new":
                    ingested += 1
            elif doc.get("verdict") in ("FALSE_POSITIVE", "UNVERIFIED") and doc.get("finding_id"):
                eng.record_triage(
                    finding_id=doc["finding_id"],
                    verdict=doc["verdict"].lower(),
                    reason=doc.get("reason"),
                    reviewer=doc.get("reviewer", "pipeline"),
                )
                triaged += 1

    distill = eng.distill(min_support=1)
    _write_report_lessons(root, distill, ingested, triaged)
    _refresh_patterns(root, distill)
    _touch_methodology(root)
    _regenerate_briefing(root, distill)

    stats = eng.stats()
    if eng.db is not None:
        eng.db.close()
    return {
        "ingested": ingested,
        "triaged": triaged,
        "classes": len(distill.get("classes", [])),
        "findings_in_db": stats["findings"],
    }


def _write_report_lessons(root: Path, distill: dict, ingested: int, triaged: int) -> None:
    lines = [
        "# Report Lessons (distilled)",
        "",
        "> AUTO-GENERATED by scripts/update_steps.py (step learn) via learning_engine.distill().",
        "> Do not edit by hand.",
        "",
        f"- Findings ingested this run: {ingested}",
        f"- Triage records this run: {triaged}",
        f"- Vuln classes with signal: {len(distill.get('classes', []))}",
        "",
    ]
    for c in distill.get("classes", []):
        lines.append(f"## {c['vuln_class']} (n={c['count']}, fp_rate={c['fp_rate']:.0%})")
        for k in c.get("top_signals", [])[:5]:
            lines.append(f"- signal: {k}")
        for lesson in c.get("lessons", [])[:3]:
            lines.append(f"- lesson: {lesson}")
        lines.append("")
    (root / LESSONS_PATH).write_text("\n".join(lines), encoding="utf-8")


def _refresh_patterns(root: Path, distill: dict) -> None:
    path = root / PATTERNS_PATH
    if not path.exists():
        return
    lines = ["# Patterns", "",
             "Recurring technical patterns observed across targets. Updated via learning engine",
             "distill + human review. Each entry: pattern, where it appears, why it works, countercheck.",
             "",
             "## How to use",
             "",
             "- Before testing a class, check `memory/targets/<vuln>.md` for the checklist.",
             "- If a pattern here matches your current target's stack, prioritize the related skill.",
             "",
             "## Patterns", ""]
    seen = 0
    for c in distill.get("classes", []):
        if c["count"] < 2:
            continue
        signals = ", ".join(c.get("top_signals", [])[:3]) or "none"
        lines.append(f"- **{c['vuln_class']}** (n={c['count']}, fp_rate={c['fp_rate']:.0%}): "
                     f"top signals `{signals}`.")
        seen += 1
    if not seen:
        lines.append("_(none yet — patterns appear after 2+ confirmed findings in a class)_")
    lines += ["", "## Signal co-occurrence notes",
              "", "- High-FP signals (see `FALSE_POSITIVE_DB.md`) are listed there, not here.",
              "- A signal is a pattern only after it appeared on 2+ distinct targets with",
              "  confirmed outcomes.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def _touch_methodology(root: Path) -> None:
    path = root / METHODOLOGY_PATH
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    marker = "> Last pipeline run:"
    text = re.sub(rf"{re.escape(marker)}.*", f"{marker} {_now()} (update_steps learn)", text)
    if marker not in text:
        text = text.rstrip() + f"\n\n{marker} {_now()} (update_steps learn)\n"
    path.write_text(text, encoding="utf-8")


def _biases_from_lessons(root: Path) -> list[str]:
    path = root / LESSONS_PATH
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    biases: list[str] = []
    for m in re.finditer(r"^## (\w+) \(n=(\d+), fp_rate=([\d.]+)%\)", text, re.M):
        biases.append(f"On {m.group(1)}: {m.group(2)} finding(s) in corpus "
                      f"(fp_rate {m.group(3)}%) — see report-lessons.md.")
    if not biases:
        biases.append("No distilled lessons yet — run the /TapToUpdate pipeline with CONFIRMED "
                      "metadata to build biases.")
    return biases


def _regenerate_briefing(root: Path, distill: dict) -> None:
    path = root / BRIEFING_PATH
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    count = _knowledge_base_count(root)
    text = re.sub(r"- \*\*Last updated:\*\* .*", f"- **Last updated:** {_now()}", text, count=1)
    text = re.sub(r"- \*\*Knowledge base:\*\* .*",
                  f"- **Knowledge base:** {count} processed write-ups (from writeups/index.md)",
                  text, count=1)
    biases = _biases_from_lessons(root)
    body = ["_(Regenerated by /TapToUpdate — learned biases from report-lessons.md + patterns.md)_"]
    body += [f"{i}. {b}" for i, b in enumerate(biases, 1)]
    block = "\n".join(body) + "\n"
    text = re.sub(
        r"(## 3\. Knowledge State \(Current Learned Biases\)\n)(.*?)(\n## 4\.)",
        lambda m: m.group(1) + "\n" + block + m.group(3),
        text, count=1, flags=re.DOTALL,
    )
    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# pipeline
# ---------------------------------------------------------------------------

def run_all(root: Path, offline: bool = False) -> dict:
    results = {
        "fetch": step_fetch(root, offline=offline),
        "process": step_process(root),
        "index": step_index(root),
        "learn": step_learn(root),
    }
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Learning pipeline steps (idempotent)")
    parser.add_argument("step", choices=["fetch", "process", "index", "learn", "all"])
    parser.add_argument("--offline", action="store_true", help="fetch: sample/offline mode")
    parser.add_argument("--root", default=str(ROOT), help="workspace root (default: repo root)")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if args.step == "all":
        results = run_all(root, offline=args.offline)
        for step, res in results.items():
            print(f"[update:{step}] {json.dumps(res, sort_keys=True)}")
        print("[update] done")
        return 0

    func = {"fetch": step_fetch, "process": step_process, "index": step_index, "learn": step_learn}[args.step]
    res = func(root) if args.step != "fetch" else func(root, offline=args.offline)
    print(f"[{args.step}] {json.dumps(res, sort_keys=True)}")
    print(f"[{args.step}] done")
    return 0


if __name__ == "__main__":
    sys.exit(main())