#!/usr/bin/env python3
"""
opus56-harness CLI — Zero-dependency Context Engineering & Verification Harness
for Claude Opus 5.6 + Sonnet 5.6 inside Claude Code.

Commands:
  python cli/opus56.py init [target_dir]       Install CLAUDE.md, hooks, and file memory
  python cli/opus56.py audit [target_dir]      Check 512+ token cache lock & repo hygiene
  python cli/opus56.py route "<task>"          Route subtask to Opus 5.6 or Sonnet 5.6
  python cli/opus56.py verify -- <command...>  Run real check & stamp progress.json on exit 0
  python cli/opus56.py status [target_dir]     Show honest Stop Gate & memory status
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hooks"))

from context_guard import audit_cache_prefix  # noqa: E402
from honest_stop_gate import evaluate_stop_gate, get_modified_code_files, read_progress  # noqa: E402
from router_hint import route_task  # noqa: E402

DEFAULT_NOTES = """# NOTES.md — File-Backed Working Memory (Opus 5.6)

## Active Goal
- Describe current milestone in 1 line.

## Locked Architecture Decisions
- (Add immutable decisions here so compacted sessions never drift.)

## Verified Paths (path:line)
- (Store lightweight pointers instead of preloading whole folders.)

## Open Blockers / Failing Edge Cases
- None recorded yet.
"""


def cmd_init(target: Path) -> int:
    target.mkdir(parents=True, exist_ok=True)
    copied = []

    src_claude = ROOT / "CLAUDE.md"
    dst_claude = target / "CLAUDE.md"
    if src_claude.exists() and not dst_claude.exists():
        shutil.copy2(src_claude, dst_claude)
        copied.append("CLAUDE.md")

    dst_settings = target / ".claude" / "settings.json"
    dst_settings.parent.mkdir(parents=True, exist_ok=True)
    if not dst_settings.exists():
        shutil.copy2(ROOT / ".claude" / "settings.json", dst_settings)
        copied.append(".claude/settings.json")

    dst_hooks = target / "hooks"
    dst_hooks.mkdir(parents=True, exist_ok=True)
    for name in ("honest_stop_gate.py", "context_guard.py", "router_hint.py"):
        src = ROOT / "hooks" / name
        dst = dst_hooks / name
        if src.exists() and src.resolve() != dst.resolve():
            shutil.copy2(src, dst)
            copied.append(f"hooks/{name}")

    notes = target / "NOTES.md"
    if not notes.exists():
        notes.write_text(DEFAULT_NOTES, encoding="utf-8")
        copied.append("NOTES.md")

    prog = target / "progress.json"
    if not prog.exists():
        prog.write_text(
            json.dumps(
                {
                    "harness": "opus56-harness",
                    "last_verified_pass_ts": 0.0,
                    "last_verified_cmd": "",
                    "verified_runs": [],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        copied.append("progress.json")

    print(f"[opus56-harness] Initialized in {target}")
    if copied:
        for item in copied:
            print(f"  + {item}")
    else:
        print("  (all harness files already present)")
    return 0


def cmd_audit(target: Path) -> int:
    cache = audit_cache_prefix(target / "CLAUDE.md")
    has_hooks = (target / ".claude" / "settings.json").exists()
    has_notes = (target / "NOTES.md").exists()
    has_prog = (target / "progress.json").exists()

    print("=== opus56-harness · Repo Audit ===")
    print(f"Target       : {target}")
    print(f"Cache Prefix : {'LOCKED' if cache['ok'] else 'WARNING'} (~{cache['tokens']} tokens; min 512)")
    for issue in cache["issues"]:
        print(f"  ! {issue}")
    print(f"Claude Hooks : {'OK' if has_hooks else 'MISSING (.claude/settings.json)'}")
    print(f"File Memory  : NOTES.md={'OK' if has_notes else 'MISSING'} | progress.json={'OK' if has_prog else 'MISSING'}")
    return 0 if (cache["ok"] and has_hooks) else 1


def cmd_route(task_words: list[str]) -> int:
    if not task_words:
        print("Provide a task string, e.g.: python cli/opus56.py route \"grep all api routes\"")
        return 1
    d = route_task(" ".join(task_words))
    print("=== opus56-harness · Smart Model Router ===")
    print(f"Model        : {d.model} ({d.tier})")
    print(f"Scores       : opus={d.opus_score} | sonnet={d.sonnet_score}")
    print(f"Max Return   : {d.max_return_bytes} bytes")
    print(f"Cost Profile : {d.estimated_input_cost_per_m}")
    print(f"Why          : {d.reason}")
    return 0


def cmd_verify(target: Path, cmd_args: list[str]) -> int:
    if cmd_args and cmd_args[0] == "--":
        cmd_args = cmd_args[1:]
    if not cmd_args:
        print("Usage: python cli/opus56.py verify -- <test or build command>")
        return 1

    cmd_str = " ".join(cmd_args)
    print(f"[opus56-harness] Running real verification: {cmd_str}")
    t0 = time.time()
    proc = subprocess.run(cmd_args, cwd=str(target))
    elapsed = round(time.time() - t0, 2)

    if proc.returncode != 0:
        print(f"[opus56-harness] VERIFICATION FAILED (exit {proc.returncode}, {elapsed}s). Stop Gate stays LOCKED.")
        return proc.returncode

    prog_path = target / "progress.json"
    data = read_progress(target) or {"harness": "opus56-harness", "verified_runs": []}
    now_ts = time.time()
    data["last_verified_pass_ts"] = now_ts
    data["last_verified_cmd"] = cmd_str
    runs = list(data.get("verified_runs") or [])
    runs.append({"cmd": cmd_str, "ts": now_ts, "elapsed_sec": elapsed, "exit": 0})
    data["verified_runs"] = runs[-20:]
    prog_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[opus56-harness] VERIFIED PASS (exit 0, {elapsed}s). Updated {prog_path.name}; Stop Gate UNLOCKED.")
    return 0


def cmd_status(target: Path) -> int:
    ok, msg = evaluate_stop_gate(target)
    mod = get_modified_code_files(target)
    prog = read_progress(target)
    print("=== opus56-harness · Live Status ===")
    print(f"Modified Code Files : {len(mod)}")
    print(f"Last Verified Cmd   : {prog.get('last_verified_cmd') or 'none'}")
    print(f"Honest Stop Gate    : {'PASS' if ok else 'BLOCKED'}")
    print(f"Detail              : {msg}")
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0

    sub = argv[0]
    rest = argv[1:]
    if sub == "init":
        return cmd_init(Path(rest[0]).resolve() if rest else Path.cwd())
    if sub == "audit":
        return cmd_audit(Path(rest[0]).resolve() if rest else Path.cwd())
    if sub == "route":
        return cmd_route(rest)
    if sub == "verify":
        return cmd_verify(Path.cwd(), rest)
    if sub == "status":
        return cmd_status(Path(rest[0]).resolve() if rest else Path.cwd())

    print(f"Unknown command: {sub}\n\n{__doc__.strip()}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
