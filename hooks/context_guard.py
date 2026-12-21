#!/usr/bin/env python3
"""
Context Guard & Prompt-Cache Prefix Auditor for Claude Code (Opus 5.6 + Sonnet 5.6).

- PreToolUse: blocks blind full-directory dumps or warns on commands likely to blow up context.
- PostToolUse: detects bloated tool outputs (> max_bytes) and emits a compact summary
  plus disk offload path so stale logs never rot the active Opus 5.6 window.
- Cache audit: verifies static CLAUDE.md prefix is >= 512 tokens and contains zero
  dynamic timestamps that would bust Anthropic's -90% prompt cache.

Zero external dependencies (Python 3.9+ stdlib only).
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

TIMESTAMP_RE = re.compile(
    r"\b20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})?\b"
)
BLOAT_CMD_PATTERNS = [
    re.compile(r"\bcat\s+\*"),
    re.compile(r"\bfind\s+\.\s*$"),
    re.compile(r"\btail\s+-n\s+[5-9]\d{3,}"),
]


def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def audit_cache_prefix(claude_md: Path) -> dict:
    if not claude_md.exists():
        return {"ok": False, "tokens": 0, "issues": ["CLAUDE.md not found"]}

    text = claude_md.read_text(encoding="utf-8", errors="replace")
    tokens = estimate_tokens(text)
    issues: list[str] = []
    if tokens < 512:
        issues.append(
            f"Prefix is ~{tokens} tokens (< 512 minimum for Opus 5.6 cache breakpoint)."
        )
    if TIMESTAMP_RE.search(text):
        issues.append(
            "Dynamic timestamp detected inside CLAUDE.md (breaks prompt cache hits)."
        )
    return {"ok": len(issues) == 0, "tokens": tokens, "issues": issues}


def check_pre_tool(payload: dict) -> tuple[bool, str]:
    tool_input = payload.get("tool_input") or {}
    cmd = str(tool_input.get("command") or "")
    for pat in BLOAT_CMD_PATTERNS:
        if pat.search(cmd):
            return (
                False,
                f"[opus56-harness] Blocked context-bloat command `{cmd}`. "
                "Use targeted `rg -n` or bounded slices (`head -n 80`) instead.",
            )
    return True, "ok"


def compact_post_output(output_text: str, offload_dir: Path, max_bytes: int = 8192) -> dict:
    raw_bytes = output_text.encode("utf-8", errors="replace")
    if len(raw_bytes) <= max_bytes:
        return {"compacted": False, "bytes": len(raw_bytes), "preview": output_text}

    offload_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(raw_bytes).hexdigest()[:10]
    out_file = offload_dir / f"tool_output_{digest}.log"
    out_file.write_bytes(raw_bytes)

    lines = output_text.splitlines()
    head = "\n".join(lines[:25])
    tail = "\n".join(lines[-15:]) if len(lines) > 40 else ""
    saved_tokens = estimate_tokens(output_text) - estimate_tokens(head + tail)

    notice = (
        f"[opus56-harness] Offloaded {len(raw_bytes):,} bytes ({len(lines)} lines, "
        f"~{saved_tokens:,} tokens saved) to {out_file.as_posix()}.\n"
        "--- HEAD (25 lines) ---\n"
        f"{head}\n"
        "--- TAIL (15 lines) ---\n"
        f"{tail}"
    )
    return {
        "compacted": True,
        "bytes": len(raw_bytes),
        "saved_tokens": max(0, saved_tokens),
        "offload_path": str(out_file),
        "preview": notice,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Opus 5.6 context bloat & cache guard")
    parser.add_argument("--mode", choices=["pre", "post", "audit"], default="audit")
    parser.add_argument("--max-bytes", type=int, default=8192)
    args = parser.parse_args()

    repo_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    if args.mode == "audit":
        res = audit_cache_prefix(repo_root / "CLAUDE.md")
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1

    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    payload = {}
    if raw:
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {}

    if args.mode == "pre":
        ok, msg = check_pre_tool(payload)
        if not ok:
            print(msg, file=sys.stderr)
            return 2
        return 0

    tool_out = str(payload.get("tool_response") or payload.get("output") or "")
    res = compact_post_output(tool_out, repo_root / ".opus56_logs", max_bytes=args.max_bytes)
    if res["compacted"]:
        print(json.dumps({"systemMessage": res["preview"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
