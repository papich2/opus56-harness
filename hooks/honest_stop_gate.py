#!/usr/bin/env python3
"""
Honest Stop Gate Hook for Claude Code (Opus 5.6 + Sonnet 5.6).

Prevents false "all tests pass / done" completions:
- Checks git status for modified source files.
- Verifies that `progress.json` records a verified test/build pass timestamp
  NEWER than the latest modified source file mtime (or accepts explicit
  hook JSON payload verification evidence).
- Returns exit code 2 (Claude Code block signal) with actionable guidance
  if source code changed without post-edit verification.

Zero external dependencies (Python 3.9+ stdlib only).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

CODE_EXTS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java",
    ".kt", ".rb", ".php", ".c", ".cpp", ".h", ".cs", ".swift", ".sql",
}


SKIP_DIRS = {".git", ".opus56_logs", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}


def get_modified_code_files(repo_root: Path) -> list[Path]:
    """Uses `git status --porcelain` when git is available, else falls back to mtime scan."""
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            files: list[Path] = []
            for raw_line in proc.stdout.splitlines():
                if len(raw_line) < 4:
                    continue
                rel = raw_line[3:].strip().strip('"')
                if " -> " in rel:
                    rel = rel.split(" -> ", 1)[1].strip('"')
                p = repo_root / rel
                if p.exists() and p.is_file() and p.suffix.lower() in CODE_EXTS:
                    files.append(p)
            return files
    except Exception:
        pass

    # Portable fallback when git is absent or folder is not yet initialized as a git repo
    found: list[Path] = []
    for p in repo_root.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in CODE_EXTS:
            found.append(p)
    return found


def read_progress(repo_root: Path) -> dict:
    pf = repo_root / "progress.json"
    if not pf.exists():
        return {}
    try:
        return json.loads(pf.read_text(encoding="utf-8"))
    except Exception:
        return {}


def evaluate_stop_gate(repo_root: Path, payload: dict | None = None) -> tuple[bool, str]:
    payload = payload or {}
    if payload.get("stop_hook_active"):
        return True, "Stop hook already satisfied on retry pass."

    modified = get_modified_code_files(repo_root)
    if not modified:
        return True, "No modified code files detected; stop allowed."

    latest_mtime = max(p.stat().st_mtime for p in modified)
    progress = read_progress(repo_root)
    last_verified_ts = float(progress.get("last_verified_pass_ts", 0.0) or 0.0)
    last_cmd = progress.get("last_verified_cmd", "")

    if last_verified_ts >= latest_mtime and last_cmd:
        return True, f"Verified pass recorded via `{last_cmd}` after latest code edit."

    names = ", ".join(p.name for p in modified[:5])
    if len(modified) > 5:
        names += f" (+{len(modified) - 5} more)"

    reason = (
        f"[opus56-harness] HONEST STOP GATE BLOCKED: Modified code files ({names}) "
        "do not have a verified passing test/build recorded after the latest edit. "
        "Run your test or build command via `python cli/opus56.py verify -- <cmd>` "
        "so real exit-0 output is logged to progress.json before finishing."
    )
    return False, reason


def main() -> int:
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    payload = {}
    if raw:
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {}

    repo_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    ok, msg = evaluate_stop_gate(repo_root, payload)
    if ok:
        print(json.dumps({"decision": "approve", "reason": msg}))
        return 0

    print(msg, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
