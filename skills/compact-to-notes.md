# Skill: Compact to NOTES.md Before Context Rot

Trigger whenever active context crosses 70% capacity:
1. Write locked decisions, modified `path:line` pointers, last verified test output, and remaining blockers to `NOTES.md`.
2. Drop verbose search dumps, raw stack traces, and old file reads.
3. Resume cleanly reading ONLY `CLAUDE.md`, `NOTES.md`, and `progress.json`.
