# fal.ai Operator

Agent-agnostic operator engine for [fal.ai](https://fal.ai) — discover, probe, refine, and run 1000+ AI models with cost awareness.

## What This Is

- **Intelligent workflow:** discover→probe→refine→final with session persistence and cost gates
- **Universal CLI:** works on any platform with Python — no MCP dependency
- **Multi-model pipelines:** author fal Workflow JSON files with validation
- **Multi-platform plugin:** Claude Code, Cursor, Codex, Gemini CLI

## What This Is Not

- Not a replacement for the [official fal MCP](https://fal.ai/docs/documentation/setting-up/mcp) — it complements it
- Not tied to any one agent runtime

## Setup

```bash
uv venv
export FAL_KEY=your_key_here
uv run python scripts/fal.py --help
```

**Prerequisites:** Python 3.10+, [uv](https://docs.astral.sh/uv/)

## Quick Start

```bash
# Generate an image
uv run python scripts/fal.py run --intent "a serene mountain landscape at sunset"

# Image-to-video with file upload
uv run python scripts/fal.py run --intent "slow cinematic zoom" --file ./photo.jpg

# Compare model pricing
uv run python scripts/fal.py price --model "fal-ai/flux/dev" --model "fal-ai/kling-video/v2.6/pro/text-to-video"

# Step-by-step workflow
uv run python scripts/fal.py discover --intent "product photo" --max-candidates 8
uv run python scripts/fal.py probe --session <id>
uv run python scripts/fal.py refine --session <id> --feedback "more dramatic lighting"
uv run python scripts/fal.py final --session <id> --confirm-expensive
```

## Skills

| Skill | Purpose |
|-------|---------|
| `fal` | All generation, editing, analysis, pricing, training — routes through operator CLI |
| `fal-workflow` | Multi-model pipeline JSON authoring with validation rules |

## Plugin Installation

**Claude Code:**
```bash
claude plugin add /path/to/fal-ai-claude-code
```

**Cursor:** Install from `.cursor-plugin/plugin.json`.

**Codex:** Follow `.codex/INSTALL.md`.

**Gemini CLI:** See `GEMINI.md`.

## Project Layout

```
fal_operator/          Core engine (stdlib-only Python)
  api.py               HTTP client for fal.ai APIs
  cli.py               CLI command handlers
  policy.py            Task classification and model ranking
  session.py           JSON session persistence
scripts/fal.py         CLI entry point
skills/
  fal/SKILL.md         Main operator skill
  fal-workflow/        Workflow JSON authoring skill
hooks/                 Session-start hooks (multi-platform)
references/            Session contract and decision policy docs
tests/                 Unit tests
```

## License

MIT
