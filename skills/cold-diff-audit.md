# Skill: Cold Diff Audit (Opus 5.6)

Run this cold audit before declaring any multi-file change finished:
1. Run `git diff --stat` and inspect every touched file line by line.
2. Verify zero debug prints, zero TODO stubs, zero weakened test assertions, and zero swallowed exceptions.
3. Confirm every modified file is covered by a real command executed via `python cli/opus56.py verify -- <cmd>`.
4. List any untested edge cases honestly in `NOTES.md`.
