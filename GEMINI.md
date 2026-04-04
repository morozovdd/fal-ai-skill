# fal.ai Skills — Gemini CLI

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
bash skills/fal/scripts/search.sh --query "flux" --limit 3
```

Requires: bash, curl, jq, `FAL_KEY` environment variable.
