#!/usr/bin/env python3
"""
Opus 5.6 vs Sonnet 5.6 Smart Task Router.

Scores any coding, research, or design subtask and routes:
- `claude-opus-5-6`: architecture, multi-file refactor, root-cause debug,
  security/diff cold audit, high-craft UI design.
- `claude-sonnet-5-6`: repo search, log triage, boilerplate, doc updates,
  unit test scaffolding, bulk mechanical renames.

Zero external dependencies.
"""
import json
import sys
from dataclasses import dataclass, asdict

OPUS_SIGNALS = {
    "architect": 3, "architecture": 3, "refactor": 3, "migrate": 3, "migration": 3,
    "root cause": 3, "race condition": 3, "deadlock": 3, "security": 3, "audit": 2,
    "design system": 3, "redesign": 3, "ui polish": 2, "layout": 2, "multi-file": 3,
    "schema": 2, "performance": 2, "debug": 2, "broken": 2, "crash": 2,
    "verify": 2, "cold review": 3, "invariant": 3, "state machine": 3,
}

SONNET_SIGNALS = {
    "grep": 3, "search": 3, "find all": 3, "list files": 3, "summarize": 2,
    "log triage": 3, "parse logs": 3, "rename": 2, "boilerplate": 3, "scaffold": 2,
    "readme": 2, "docs": 2, "docstring": 3, "comment": 2, "format": 3,
    "lint": 2, "mock data": 2, "changelog": 2, "extract": 2, "scan": 2,
}


@dataclass
class RouteDecision:
    model: str
    tier: str
    opus_score: int
    sonnet_score: int
    max_return_bytes: int
    reason: str
    estimated_input_cost_per_m: str


def route_task(task: str) -> RouteDecision:
    low = task.lower()
    opus_score = sum(w for kw, w in OPUS_SIGNALS.items() if kw in low)
    sonnet_score = sum(w for kw, w in SONNET_SIGNALS.items() if kw in low)

    if opus_score >= sonnet_score and opus_score > 0:
        return RouteDecision(
            model="claude-opus-5-6",
            tier="LEAD",
            opus_score=opus_score,
            sonnet_score=sonnet_score,
            max_return_bytes=8192,
            reason="High-leverage reasoning, multi-file edit, design, or root-cause verification.",
            estimated_input_cost_per_m="$4.00 uncached / $0.40 cached (-90%)",
        )

    if sonnet_score > opus_score:
        return RouteDecision(
            model="claude-sonnet-5-6",
            tier="WORKER",
            opus_score=opus_score,
            sonnet_score=sonnet_score,
            max_return_bytes=1024,
            reason="Breadth search, log triage, or mechanical work; isolate noise in subagent and return <= 1 KB brief.",
            estimated_input_cost_per_m="Sonnet worker tier (isolates raw logs from Opus window)",
        )

    return RouteDecision(
        model="claude-opus-5-6",
        tier="LEAD",
        opus_score=opus_score,
        sonnet_score=sonnet_score,
        max_return_bytes=8192,
        reason="Ambiguous task defaults to Opus 5.6 lead to plan before delegating.",
        estimated_input_cost_per_m="$4.00 uncached / $0.40 cached (-90%)",
    )


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python hooks/router_hint.py \"<task description>\"", file=sys.stderr)
        return 1
    task = " ".join(sys.argv[1:])
    print(json.dumps(asdict(route_task(task)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
