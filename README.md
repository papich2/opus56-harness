<p align="center">
  <img src="assets/banner.svg" alt="opus56-harness — Claude Opus 5.6 + Sonnet 5.6 Engineering Harness" width="100%" />
</p>

<p align="center">
  <a href="#quickstart"><img src="https://img.shields.io/badge/Claude-Opus%205.6%20%2B%20Sonnet%205.6-D97757?style=for-the-badge" alt="Claude Opus 5.6 + Sonnet 5.6"></a>
  <a href="#how-it-works"><img src="https://img.shields.io/badge/Dependencies-Zero%20(Python%20Stdlib)-1E7F5C?style=for-the-badge" alt="Zero Dependencies"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-1C1A19?style=for-the-badge" alt="MIT License"></a>
</p>

# opus56-harness

**Stop running Claude Opus 5.6 naked inside a raw chat window.**

Anthropic just dropped **Claude Opus 5.6** and **Claude Sonnet 5.6** (`$4/$20` per M tokens, `512`-token prompt caching, multi-file precision, honest self-reporting). Yet most people still let 100 turns of stale tool outputs rot their context window, pay full `$4.00/M` uncached input bills because of broken prefixes, and let agents claim "tests pass" without running anything after the final edit.

`opus56-harness` is a **zero-dependency, drop-in Claude Code harness** that implements Anthropic's published Context Engineering & Multi-Agent patterns in under 30 seconds:

- **Context Guard (`hooks/context_guard.py`):** Blocks blind full-repo dumps (`PreToolUse`), offloads bloated tool outputs (`> 8 KB`) to `.opus56_logs/` (`PostToolUse`), and audits your `CLAUDE.md` prefix so it stays `>= 512` tokens with zero dynamic timestamps (`-90%` cached input cost: `$4.00 -> $0.40/M`).
- **Honest Stop Gate (`hooks/honest_stop_gate.py`):** A real Claude Code `Stop` hook that inspects `git status` and **blocks Claude from claiming "done"** if any modified source file is newer than the last verified exit-0 test/build recorded in `progress.json`.
- **Opus 5.6 / Sonnet 5.6 Smart Router (`hooks/router_hint.py`):** Classifies subtasks so Opus 5.6 stays on architecture, multi-file diffs, UI polish, and cold verification while parallel Sonnet 5.6 workers absorb noisy grep/log triage and return `<= 1 KB` briefs.
- **File-Backed Memory (`NOTES.md` + `progress.json`):** Keeps decisions, `path:line` pointers, and verified run history on disk so context resets at 70% capacity never lose state.

---

## Raw Claude Code vs `opus56-harness`

| Failure Mode | Raw Claude Code | With `opus56-harness` |
| --- | --- | --- |
| **Stale tool logs** | 100K+ tokens of dead stack traces rot recall | Offloaded to `.opus56_logs/` above 8 KB (keeps 25-line head + 15-line tail) |
| **Prompt cache hits** | Broken by dynamic timestamps or short prefixes | Audited frozen `512+` token `CLAUDE.md` (`$4.00 -> $0.40/M` on Opus 5.6) |
| **Model spend** | Burns Opus 5.6 tokens on dumb grep & log reads | Routes search/triage to Sonnet 5.6 workers (`<= 1 KB` distilled brief) |
| **Fake "all tests pass"** | Agent stops after editing without re-running checks | `Stop` hook compares `git status` mtimes vs `progress.json` & blocks exit |
| **Long multi-hour runs** | Drifts and forgets decisions past turn 50 | Compacts cleanly into `NOTES.md` + `progress.json` at 70% window |

---

## Architecture

```text
  [ User Task ]
        │
        ▼
  ┌───────────────────────────────────────────────────────────┐
  │  Frozen Static Prefix (CLAUDE.md · >= 512 tokens · -90%)  │
  └───────────────────────────────────────────────────────────┘
        │
        ▼
  ┌──────────────────────────┐        ┌──────────────────────────────┐
  │  Claude Opus 5.6 (Lead)  │ ◄────► │  Claude Sonnet 5.6 (Workers) │
  │  Plan · Diff · UI · QA   │  1 KB  │  Grep · Log Triage · Docs    │
  └──────────────────────────┘  brief └──────────────────────────────┘
        │                                       │
        ├── Pre/Post Hook: context_guard.py ────┘ (offloads > 8 KB logs)
        ├── File Memory  : NOTES.md + progress.json (survives compaction)
        └── Stop Hook    : honest_stop_gate.py (blocks unverified edits)
```

---

## Quickstart

### 1. Clone & install into any repo (Zero Dependencies, Python 3.9+)

**macOS / Linux:**
```bash
git clone https://github.com/papich2/opus56-harness.git
cd opus56-harness
./install.sh /path/to/your-project
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/papich2/opus56-harness.git
cd opus56-harness
.\install.ps1 C:\path\to\your-project
```

Or run the CLI directly inside any project:
```bash
python cli/opus56.py init /path/to/your-project
python cli/opus56.py audit /path/to/your-project
```

### 2. Everyday Commands

```bash
# Check if your CLAUDE.md cache prefix (>= 512 tokens, zero timestamps) & hooks are clean
python cli/opus56.py audit

# Route a task between Claude Opus 5.6 (Lead) and Sonnet 5.6 (Worker)
python cli/opus56.py route "Refactor multi-file auth middleware and fix token race condition"
python cli/opus56.py route "grep all API routes and summarize error logs"

# Run your real test or build command and stamp progress.json (unlocks the Honest Stop Gate)
python cli/opus56.py verify -- pytest -q

# Check live Stop Gate status before ending a session
python cli/opus56.py status
```

---

## Repository Structure

```text
opus56-harness/
├── CLAUDE.md                  # Frozen 512+ token Opus 5.6 + Sonnet 5.6 project contract
├── .claude/
│   └── settings.json          # Wired PreToolUse, PostToolUse, and Stop Claude Code hooks
├── hooks/
│   ├── context_guard.py       # Blocks blind dumps, offloads >8KB logs, audits cache prefix
│   ├── honest_stop_gate.py    # Blocks completion if code changed after last verified pass
│   └── router_hint.py         # Opus 5.6 vs Sonnet 5.6 task router
├── cli/
│   └── opus56.py              # Zero-dependency CLI (init, audit, route, verify, status)
├── skills/
│   ├── cold-diff-audit.md     # Cold diff verification checklist
│   ├── ui-studio-polish.md    # Opus 5.6 frontend craft & contrast rubric
│   └── compact-to-notes.md    # 70%-window compaction procedure
├── tests/
│   └── test_harness.py        # Full unittest suite verifying hooks, cache audit & CLI
├── assets/
│   └── banner.svg             # Dark Anthropic-palette repo header banner
├── install.sh                 # macOS / Linux installer
└── install.ps1                # Windows PowerShell installer
```

---

## Run Tests

```bash
python -m unittest discover -s tests -v
```

---

## License

MIT — fork it, wire it into Claude Code, and stop paying for context rot.
