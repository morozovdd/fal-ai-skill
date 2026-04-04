# fal.ai Operator — Gemini CLI

This plugin provides fal.ai skills. Load the fal skill using `activate_skill`:

## Available Skills

- **fal** — Image/video/audio/3D generation, editing, analysis, model discovery, pricing, training
- **fal-workflow** — Multi-model pipeline workflow JSON authoring

## Tool Mapping

| Claude Code Tool | Gemini CLI Equivalent |
|---|---|
| `Bash` | `shell` |
| `Read` | `read_file` |
| `Write` | `write_file` |
| `Glob` | `glob` |
| `Grep` | `grep` |
| `Skill` | `activate_skill` |

## Quick Start

```bash
uv run python scripts/fal.py run --intent "generate a sunset photo"
```

Requires: Python 3.10+, `uv`, `FAL_KEY` environment variable.
