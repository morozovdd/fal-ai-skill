# fal.ai Skills — Codex Setup

This plugin provides fal.ai skills for model discovery, execution, and multi-model pipeline authoring.

## Prerequisites

- bash
- curl
- jq
- `FAL_KEY` environment variable

## Usage

Read `skills/fal/SKILL.md` for the full workflow guide. Quick test:

```bash
bash skills/fal/scripts/search.sh --query "flux" --limit 3
```

For multi-model pipeline workflows, read `skills/fal-workflow/SKILL.md`.
