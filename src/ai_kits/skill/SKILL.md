---
name: ai-kits
description: Pick and install the right AI Kit by Ali for a task - defects in product photos, wasted electricity in a building, or lost solar production. Use when the user has product photos, electricity meter readings or solar inverter files to check and no matching kit is installed, or asks which AI kits exist.
license: MIT
compatibility: Needs the ai-kits command (Python package ai-kits-by-ali)
---

# Pick the right kit

1. Run `ai-kits list --json`. If a kit fits, run `ai-kits info KIT --json` and compare what it needs with what the user has.
2. If nothing fits, say so and go on without a kit. Do not stretch a kit to another task.
3. If the kit is not installed, tell the user what it does, its accuracy and its download size, and ask before you install it.
4. After a yes: `ai-kits add KIT --for claude --json` (Codex: `--for codex`). Then read the new skill file in `.claude/skills` or `.agents/skills` and follow it.

Never open `.env` and never ask for an API key in the chat. The checks need no key.
