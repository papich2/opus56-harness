import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "hooks"))
sys.path.insert(0, str(REPO_ROOT / "cli"))

import context_guard
import honest_stop_gate
import opus56
import router_hint


class TestOpus56Harness(unittest.TestCase):
    def test_claude_md_prefix_is_cache_safe(self):
        res = context_guard.audit_cache_prefix(REPO_ROOT / "CLAUDE.md")
        self.assertTrue(res["ok"], f"CLAUDE.md cache audit failed: {res}")
        self.assertGreaterEqual(res["tokens"], 512)

    def test_context_guard_flags_dynamic_timestamp(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "CLAUDE.md"
            f.write_text("Rule block. " * 250 + "\nUpdated: 2026-12-21T22:44:00Z\n", encoding="utf-8")
            res = context_guard.audit_cache_prefix(f)
            self.assertFalse(res["ok"])
            self.assertTrue(any("timestamp" in x.lower() for x in res["issues"]))

    def test_context_guard_offloads_bloated_output(self):
        with tempfile.TemporaryDirectory() as td:
            big = "\n".join(f"line {i}: verbose debug log payload 1234567890" for i in range(400))
            res = context_guard.compact_post_output(big, Path(td) / ".logs", max_bytes=2048)
            self.assertTrue(res["compacted"])
            self.assertGreater(res["saved_tokens"], 1000)
            self.assertTrue(Path(res["offload_path"]).exists())

    def test_pre_tool_blocks_wildcard_cat(self):
        ok, msg = context_guard.check_pre_tool({"tool_input": {"command": "cat *"}})
        self.assertFalse(ok)
        self.assertIn("Blocked", msg)

    def test_router_splits_opus_and_sonnet_correctly(self):
        d_opus = router_hint.route_task("Refactor multi-file auth architecture and fix race condition")
        self.assertEqual(d_opus.model, "claude-opus-5-6")
        self.assertEqual(d_opus.tier, "LEAD")

        d_sonnet = router_hint.route_task("grep and parse logs to summarize warnings and update docs")
        self.assertEqual(d_sonnet.model, "claude-sonnet-5-6")
        self.assertEqual(d_sonnet.tier, "WORKER")
        self.assertEqual(d_sonnet.max_return_bytes, 1024)

    def test_honest_stop_gate_blocks_unverified_edit_and_passes_after_verify(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            app = repo / "app.py"
            app.write_text("print('v1')\n", encoding="utf-8")

            # Code exists without verification -> Stop Gate MUST block
            ok_before, reason_before = honest_stop_gate.evaluate_stop_gate(repo)
            self.assertFalse(ok_before)
            self.assertIn("BLOCKED", reason_before)

            # Run real verification via opus56.cmd_verify -> Stop Gate MUST unlock
            time.sleep(0.05)
            rc = opus56.cmd_verify(repo, [sys.executable, "-c", "print('ok')"])
            self.assertEqual(rc, 0)
            ok_after, reason_after = honest_stop_gate.evaluate_stop_gate(repo)
            self.assertTrue(ok_after, reason_after)

            # Edit file again after verification -> Stop Gate MUST block again
            time.sleep(0.05)
            app.write_text("print('v2')\n", encoding="utf-8")
            ok_stale, _ = honest_stop_gate.evaluate_stop_gate(repo)
            self.assertFalse(ok_stale)

    def test_cli_init_and_audit(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "demo_repo"
            self.assertEqual(opus56.cmd_init(target), 0)
            self.assertEqual(opus56.cmd_audit(target), 0)
            self.assertTrue((target / "NOTES.md").exists())
            self.assertTrue((target / "progress.json").exists())
            self.assertTrue((target / ".claude" / "settings.json").exists())


if __name__ == "__main__":
    unittest.main()
