# fal.ai Skills

Agent-agnostic skills for [fal.ai](https://fal.ai) — discover, probe, refine, and run 1000+ AI models with cost awareness. Zero Python dependency.

## What This Is

- **Intelligent workflow:** SKILL.md-driven discover->probe->refine->final with cost gates
- **Zero-dependency scripts:** bash + curl + jq — no Python, no venv, no package manager
- **Multi-model pipelines:** author fal Workflow JSON files with validation
- **Multi-platform plugin:** Claude Code, Cursor, Codex, Gemini CLI

## What This Is Not

- Not a replacement for the [official fal MCP](https://fal.ai/docs/documentation/setting-up/mcp) — it complements it
- Not tied to any one agent runtime

## Setup

```bash
export FAL_KEY=your_key_here
bash skills/fal/scripts/search.sh --query "flux" --limit 3
```

**Prerequisites:** bash, [curl](https://curl.se/), [jq](https://jqlang.github.io/jq/)

## Quick Start

```bash
# Discover models
bash skills/fal/scripts/search.sh --query "image generation" --category "text-to-image" --limit 5

# Check pricing
bash skills/fal/scripts/pricing.sh --model "fal-ai/flux/dev"

# Generate an image
bash skills/fal/scripts/run.sh --model "fal-ai/flux/dev" --prompt "a sunset over mountains"

# Async video generation
bash skills/fal/scripts/queue.sh submit --model "fal-ai/kling-video/v2.6/pro/text-to-video" --prompt "cinematic sunset"

# Upload a file
bash skills/fal/scripts/upload.sh --file ./photo.jpg

# Search documentation
bash skills/fal/scripts/docs.sh --query "flux lora"
```

## Skills

| Skill | Purpose |
|-------|---------|
| `fal` | All generation, editing, analysis, pricing, training — workflow brain + bash scripts |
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
skills/
  fal/
    SKILL.md             Workflow brain (instructions + rules)
    lib/common.sh        Shared auth, HTTP, jq helpers
    scripts/
      search.sh          Model discovery
      schema.sh          Model schema lookup
      pricing.sh         Pricing lookup
      run.sh             Sync execution (with auto-upload)
      queue.sh           Async job lifecycle
      upload.sh          File upload to CDN
      docs.sh            Documentation search
  fal-workflow/
    SKILL.md             Workflow JSON authoring rules
hooks/                   Session-start hooks (multi-platform)
```

## License

MIT
