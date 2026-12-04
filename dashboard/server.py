"""Local GUI control surface for the AI-Hunting workspace.

Serves a single-page dashboard and proxies the workspace's opencode commands
(`.opencode/commands/*.md`) as background jobs, plus read-only views over the
`testing/`, `memory/` and skills artifacts.

Run:  python3 dashboard/server.py
Open: http://127.0.0.1:9000
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
COMMANDS_DIR = ROOT / ".opencode" / "commands"
OPENCODE = os.environ.get("OPENCODE_BIN") or shutil.which("opencode") or "opencode"

# Model handling. The free OpenCode tiers are per-model rate limited and can
# silently exhaust, so every job pins an explicit model and the GUI can switch.
MODEL_CHOICES = [
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/hy4-flash-free",
    "opencode/big-pickle",
    "opencode/deepseek-v4.1-flash-free",
    "deepseek/deepseek-v4-pro",
    "deepseek/deepseek-flash",
]
DEFAULT_MODEL = os.environ.get("DASH_MODEL") or MODEL_CHOICES[0]
# Kill a job that produces no output for this long (model stall / quota hang).
STALL_TIMEOUT = int(os.environ.get("DASH_STALL_TIMEOUT", "300"))
FATAL_PATTERNS = (
    "free usage limit reached",
    "insufficient balance",
    "ai_apicallerror",
    "stream error",
    "rate limit",
)

MAX_LOG_LINES = 20000
MAX_FILE_BYTES = 2_000_000
ALLOWED_ROOTS = ["testing", "memory", "logs", "writeups", "skills", "references", "wordlist", "runtime"]

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][A-Za-z0-9]")

ACTION_DEFS = [
    ("TapToRecon", "TapToRecon", "Scope-safe discovery", "Discovery", "cyan", True),
    ("TapToDork", "TapToDork", "Passive OSINT / search", "Discovery", "blue", True),
    ("TapToUnderstand", "TapToUnderstand", "Map app, no payloads", "Discovery", "indigo", True),
    ("TapToHunt", "TapToHunt", "Autonomous exploit loop", "Attack", "red", True),
    ("TapToScan", "TapToScan", "Exploit-first triage", "Attack", "orange", True),
    ("TapToReport", "TapToReport", "Build from confirmed only", "Output", "green", False),
    ("TapToMindmap", "TapToMap", "Graph assets & findings", "Output", "teal", False),
    ("TapToUpdate", "TapToUpdate", "Fetch, index, learn", "System", "purple", False),
]


def _load_actions() -> List[dict]:
    out = []
    for action_id, label, blurb, group, tone, needs_target in ACTION_DEFS:
        out.append({
            "id": action_id,
            "label": label,
            "blurb": blurb,
            "group": group,
            "tone": tone,
            "target_required": needs_target,
            "command": f"/{action_id}",
        })
    return out


ACTIONS = {a["id"]: a for a in _load_actions()}


# --------------------------------------------------------------------------- #
# Job runner
# --------------------------------------------------------------------------- #
class Job:
    def __init__(self, action: str, target: str, auto: bool, cmd: List[str], model: str = ""):
        self.id = uuid.uuid4().hex[:12]
        self.action = action
        self.target = target
        self.auto = auto
        self.model = model
        self.cmd = cmd
        self.log: List[str] = []
        self.proc: Optional[subprocess.Popen] = None
        self.status = "running"
        self.returncode: Optional[int] = None
        self.started = time.time()
        self.ended: Optional[float] = None
        self.last_activity = time.time()
        self.fatal = False
        self._lock = threading.Lock()

    def append(self, line: str) -> None:
        with self._lock:
            self.log.append(line)
            self.last_activity = time.time()
            low = line.lower()
            if any(p in low for p in FATAL_PATTERNS):
                self.fatal = True
            if len(self.log) > MAX_LOG_LINES:
                del self.log[: len(self.log) - MAX_LOG_LINES]

    def snapshot(self, offset: int) -> dict:
        with self._lock:
            lines = self.log[offset:]
            new_offset = len(self.log)
        duration = (self.ended or time.time()) - self.started
        return {
            "id": self.id,
            "action": self.action,
            "target": self.target,
            "auto": self.auto,
            "model": self.model,
            "status": self.status,
            "returncode": self.returncode,
            "started": self.started,
            "ended": self.ended,
            "duration": round(duration, 1),
            "offset": new_offset,
            "log": "\n".join(lines),
        }

    def meta(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "target": self.target,
            "auto": self.auto,
            "model": self.model,
            "status": self.status,
            "returncode": self.returncode,
            "started": self.started,
            "ended": self.ended,
            "duration": round((self.ended or time.time()) - self.started, 1),
        }


JOBS: Dict[str, Job] = {}
JOBS_LOCK = threading.Lock()


def _strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def _reader(job: Job) -> None:
    assert job.proc is not None and job.proc.stdout is not None
    try:
        for raw in job.proc.stdout:
            job.append(_strip_ansi(raw.rstrip("\n")))
    finally:
        rc = job.proc.wait()
        job.returncode = rc
        if job.status == "running":
            job.status = "done" if rc == 0 else "failed"
        job.ended = time.time()


def _watchdog(job: Job) -> None:
    """Fail fast when the model stalls or reports a quota/provider error.

    Free OpenCode models can exhaust their quota mid-run; opencode then idles
    with no output instead of exiting, leaving the job stuck on its last line.
    """
    while True:
        time.sleep(5)
        if job.status != "running":
            return
        idle = time.time() - job.last_activity
        if job.fatal or idle > STALL_TIMEOUT:
            if job.status != "running":
                return
            reason = (
                "model/provider error (quota, balance, or stream failure)"
                if job.fatal
                else f"no output for {int(idle)}s (model stalled or quota exhausted)"
            )
            job.status = "failed"
            job.append(f"-- job failed: {reason}; terminating --")
            try:
                if job.proc:
                    os.killpg(os.getpgid(job.proc.pid), signal.SIGTERM)
            except ProcessLookupError:
                pass
            return


class StartJob(BaseModel):
    action: str
    target: str = ""
    auto: bool = True
    model: str = ""


def _start_job(req: StartJob) -> Job:
    action = req.action.strip()
    if action not in ACTIONS:
        raise HTTPException(status_code=400, detail=f"unknown action: {action}")
    target = (req.target or "").strip()
    if target.startswith(("http://", "https://")):
        target = urlparse(target).hostname or target
    if ACTIONS[action]["target_required"] and not target:
        raise HTTPException(status_code=400, detail="target required for this action")

    model = (req.model or "").strip() or DEFAULT_MODEL

    cmd = [OPENCODE, "run", "--command", action]
    if req.auto:
        cmd.append("--auto")
    cmd.extend(["--model", model])
    if target:
        cmd.append(target)

    job = Job(action, target, req.auto, cmd, model)
    with JOBS_LOCK:
        running = sum(1 for j in JOBS.values() if j.status == "running")
        if running >= 4:
            raise HTTPException(status_code=429, detail="too many concurrent jobs (max 4)")
        JOBS[job.id] = job

    try:
        job.proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            start_new_session=True,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
    except FileNotFoundError:
        job.status = "failed"
        job.ended = time.time()
        job.returncode = 127
        job.append(f"opencode binary not found: {OPENCODE}")
        return job

    job.append(f"$ {' '.join(cmd)}")
    threading.Thread(target=_reader, args=(job,), daemon=True).start()
    threading.Thread(target=_watchdog, args=(job,), daemon=True).start()
    return job


# --------------------------------------------------------------------------- #
# Filesystem helpers
# --------------------------------------------------------------------------- #
def _safe_path(rel: str, must_exist: bool = True) -> Path:
    rel = (rel or "").strip().lstrip("/")
    candidate = (ROOT / rel).resolve()
    try:
        candidate.relative_to(ROOT)
    except ValueError:
        raise HTTPException(status_code=400, detail="path escapes workspace")
    if candidate != ROOT:
        allowed = False
        for root_name in ALLOWED_ROOTS:
            try:
                candidate.relative_to((ROOT / root_name).resolve())
                allowed = True
                break
            except ValueError:
                continue
        if not allowed:
            raise HTTPException(status_code=403, detail="path outside readable roots")
    if must_exist and not candidate.exists():
        raise HTTPException(status_code=404, detail="not found")
    return candidate


def _count_files(path: Path, names: List[str]) -> int:
    total = 0
    for name in names:
        d = path / name
        if d.is_dir():
            total += sum(1 for p in d.rglob("*") if p.is_file())
    return total


def _target_counts(path: Path) -> dict:
    return {
        "notes": _count_files(path, ["notes"]),
        "reports": _count_files(path, ["reports"]),
        "evidence": _count_files(path, ["evidence"]),
        "requests": _count_files(path, ["requests"]),
        "responses": _count_files(path, ["responses"]),
    }


def _rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def _overview() -> dict:
    testing = ROOT / "testing"
    targets: List[dict] = []
    tree: List[dict] = []
    if testing.is_dir():
        for root in sorted(p for p in testing.iterdir() if p.is_dir()):
            children = []
            for sub in sorted(p for p in root.iterdir() if p.is_dir()):
                counts = _target_counts(sub)
                if any(counts.values()):
                    targets.append({"path": _rel(sub), "name": sub.name, "root": root.name, "counts": counts})
                    children.append({"path": _rel(sub), "name": sub.name, "counts": counts})
            tree.append({"path": _rel(root), "name": root.name, "children": children})

    totals = {"notes": 0, "reports": 0, "evidence": 0, "requests": 0, "responses": 0}
    for t in targets:
        for k in totals:
            totals[k] += t["counts"].get(k, 0)

    skills = _skills()
    ledger = ROOT / "memory" / "CONTEXT_LEDGER.md"
    ledger_tail = ""
    if ledger.exists():
        lines = ledger.read_text(errors="replace").splitlines()
        ledger_tail = "\n".join(lines[-40:])

    return {
        "workspace": "AI-HuntingAgent",
        "opencode": OPENCODE,
        "models": MODEL_CHOICES,
        "default_model": DEFAULT_MODEL,
        "actions": list(ACTIONS.values()),
        "targets": targets,
        "target_tree": tree,
        "totals": totals,
        "skills": skills,
        "ledger_tail": ledger_tail,
        "counts": {
            "targets": len(targets),
            "skills": len(skills),
            "jobs_running": sum(1 for j in JOBS.values() if j.status == "running"),
        },
    }


def _skills() -> List[dict]:
    reg = ROOT / "runtime" / "registry.json"
    if not reg.exists():
        return []
    try:
        data = json.loads(reg.read_text())
    except Exception:
        return []
    out = []
    for key, s in data.get("skills", {}).items():
        out.append(
            {
                "id": key,
                "name": s.get("name", key),
                "phase": s.get("phase", ""),
                "severity": s.get("severity", ""),
                "file": s.get("file", ""),
                "tags": s.get("tags", []),
            }
        )
    order = {"recon": 0, "attack": 1, "exploit": 1, "test": 2, "output": 3}
    out.sort(key=lambda x: (order.get(x["phase"], 9), x["name"]))
    return out


def _findings() -> List[dict]:
    out: List[dict] = []
    testing = ROOT / "testing"
    if not testing.is_dir():
        return out
    for d in testing.rglob("*"):
        if d.is_dir() and d.name in ("reports", "evidence"):
            for f in d.rglob("*"):
                if f.is_file():
                    out.append(
                        {
                            "name": f.name,
                            "path": _rel(f),
                            "kind": d.name,
                            "target": _rel(d.parent),
                            "size": f.stat().st_size,
                            "mtime": f.stat().st_mtime,
                        }
                    )
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out


# --------------------------------------------------------------------------- #
# App
# --------------------------------------------------------------------------- #
app = FastAPI(title="TapToHunt Dashboard", docs_url=None, redoc_url=None)


@app.get("/api/overview")
def api_overview() -> dict:
    return _overview()


@app.get("/api/jobs")
def api_jobs() -> dict:
    with JOBS_LOCK:
        jobs = sorted(JOBS.values(), key=lambda j: j.started, reverse=True)
    return {"jobs": [j.meta() for j in jobs]}


@app.post("/api/jobs")
def api_start_job(req: StartJob) -> dict:
    job = _start_job(req)
    return job.meta()


@app.get("/api/jobs/{job_id}")
def api_job(job_id: str, offset: int = 0) -> dict:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return job.snapshot(max(0, offset))


@app.post("/api/jobs/{job_id}/stop")
def api_stop_job(job_id: str) -> dict:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    if job.status != "running" or not job.proc:
        return job.meta()
    try:
        os.killpg(os.getpgid(job.proc.pid), signal.SIGTERM)
    except ProcessLookupError:
        pass
    job.status = "stopped"
    job.append("-- stop requested --")
    return job.meta()


@app.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: str) -> dict:
    job = JOBS.pop(job_id, None)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    if job.status == "running" and job.proc:
        try:
            os.killpg(os.getpgid(job.proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
    return {"ok": True}


@app.get("/api/targets")
def api_targets() -> dict:
    return {"tree": _overview()["target_tree"]}


@app.get("/api/list")
def api_list(path: str = Query("testing")) -> dict:
    p = _safe_path(path)
    if not p.is_dir():
        raise HTTPException(status_code=400, detail="not a directory")
    entries = []
    for child in sorted(p.iterdir(), key=lambda c: (not c.is_dir(), c.name.lower())):
        if child.name.startswith("."):
            continue
        try:
            stat = child.stat()
        except OSError:
            continue
        entries.append(
            {
                "name": child.name,
                "path": _rel(child),
                "type": "dir" if child.is_dir() else "file",
                "size": stat.st_size if child.is_file() else 0,
                "mtime": stat.st_mtime,
            }
        )
    parent = None
    if p != ROOT:
        parent = _rel(p.parent)
    return {"path": _rel(p), "parent": parent, "entries": entries}


@app.get("/api/file", response_class=PlainTextResponse)
def api_file(path: str) -> PlainTextResponse:
    p = _safe_path(path)
    if not p.is_file():
        raise HTTPException(status_code=400, detail="not a file")
    if p.stat().st_size > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="file too large to preview")
    try:
        return PlainTextResponse(p.read_text(errors="replace"))
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/raw")
def api_raw(path: str) -> FileResponse:
    p = _safe_path(path)
    if not p.is_file():
        raise HTTPException(status_code=400, detail="not a file")
    return FileResponse(p)


@app.get("/api/skills")
def api_skills() -> dict:
    return {"skills": _skills()}


@app.get("/api/skill", response_class=PlainTextResponse)
def api_skill(name: str) -> PlainTextResponse:
    for s in _skills():
        if s["id"] == name or s["name"].lower() == name.lower():
            p = (ROOT / s["file"]).resolve()
            try:
                p.relative_to(ROOT)
            except ValueError:
                raise HTTPException(status_code=400, detail="bad skill path")
            if not p.exists():
                raise HTTPException(status_code=404, detail="skill file missing")
            return PlainTextResponse(p.read_text(errors="replace"))
    raise HTTPException(status_code=404, detail="skill not found")


@app.get("/api/findings")
def api_findings() -> dict:
    return {"findings": _findings()}


@app.get("/api/memory")
def api_memory() -> dict:
    ledger = ROOT / "memory" / "CONTEXT_LEDGER.md"
    fp = ROOT / "memory" / "FALSE_POSITIVE_DB.md"
    ledger_tail = ""
    if ledger.exists():
        ledger_tail = "\n".join(ledger.read_text(errors="replace").splitlines()[-60:])
    fp_lines: List[str] = []
    if fp.exists():
        for line in fp.read_text(errors="replace").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and stripped not in ("---",):
                fp_lines.append(stripped)
    return {"ledger_tail": ledger_tail, "fp_entries": fp_lines[-40:], "fp_count": len(fp_lines)}


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI-Hunting dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("DASH_PORT", "9000")))
    args = parser.parse_args()
    print(f"[TapToHunt] workspace = {ROOT}")
    print(f"[TapToHunt] opencode  = {OPENCODE}")
    print(f"[TapToHunt] listening = http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
