# fal.ai Operator — Codex Setup

This plugin provides an intent-first fal.ai operator with model discovery, pricing, probing, and refinement.

## Prerequisites

- Python 3.10+
- `uv` package manager
- `FAL_KEY` environment variable

## Usage

Read `skills/fal/SKILL.md` for the full operator guide. The primary interface is:

```bash
uv run python scripts/fal.py run --intent "your task description" [--file input.jpg]
```

For multi-model pipeline workflows, read `skills/fal-workflow/SKILL.md`.
