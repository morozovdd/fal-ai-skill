---
name: fal
description: Use for any fal.ai task — image/video/audio/3D generation, editing, analysis, model discovery, pricing, training. Triggers on "generate", "create", "edit", "upscale", "restore", "transcribe", "train", "fal pricing", "fal models", or any media AI task.
---

<SUBAGENT-STOP>
If you were dispatched as a subagent to execute a specific task, skip this skill.
</SUBAGENT-STOP>

# fal Operator

Intent-first operator for fal.ai: discover models, probe cheaply, refine from feedback, execute with cost awareness.

## Prerequisites

- Python 3.10+
- `uv` package manager
- `FAL_KEY` environment variable (get one at https://fal.ai/dashboard/keys)

## Core Workflow

```dot
digraph fal_workflow {
    "Intent" [shape=doublecircle];
    "Discover candidates" [shape=box];
    "Check pricing" [shape=box];
    "Probe (cheap sample)" [shape=box];
    "Review probe?" [shape=diamond];
    "Refine with feedback" [shape=box];
    "Final execution" [shape=box];
    "Result" [shape=doublecircle];

    "Intent" -> "Discover candidates";
    "Discover candidates" -> "Check pricing";
    "Check pricing" -> "Probe (cheap sample)";
    "Probe (cheap sample)" -> "Review probe?";
    "Review probe?" -> "Refine with feedback" [label="needs work"];
    "Review probe?" -> "Final execution" [label="looks good"];
    "Refine with feedback" -> "Probe (cheap sample)";
    "Final execution" -> "Result";
}
```

The operator can run the full pipeline automatically or step-by-step:

```bash
# Full pipeline: discover -> probe -> final
uv run python scripts/fal.py run --intent "cinematic 5s teaser from this image" --file ./input.jpg

# Or step by step:
uv run python scripts/fal.py discover --intent "stylized product photo" --max-candidates 8
uv run python scripts/fal.py probe --session <id>
uv run python scripts/fal.py refine --session <id> --feedback "more dramatic lighting"
uv run python scripts/fal.py final --session <id> --confirm-expensive
```

## Commands

| Command | Purpose | Example |
|---------|---------|---------|
| `run` | Full intent-first workflow | `run --intent "sunset photo" --file img.jpg` |
| `discover` | Find and rank model candidates | `discover --intent "product photo" --max-candidates 8` |
| `schema` | Fetch model input/output schema | `schema --model "fal-ai/flux/dev"` |
| `price` | Get pricing for models | `price --model "fal-ai/flux/dev" --units 4` |
| `probe` | Run a cheap exploratory sample | `probe --session <id>` |
| `refine` | Feedback loop + re-probe | `refine --session <id> --feedback "brighter"` |
| `final` | Execute with full arguments | `final --session <id> --confirm-expensive` |
| `job` | Check/cancel async requests | `job status --model "..." --request-id "..."` |
| `upload` | Upload files to fal CDN | `upload ./photo.jpg ./video.mp4` |
| `docs` | Search fal documentation | `docs --query "flux lora training"` |

All commands accept `--json` for machine-readable output.

## Common Patterns

```bash
# Generate an image
uv run python scripts/fal.py run --intent "a serene mountain landscape at sunset"

# Image-to-video
uv run python scripts/fal.py run --intent "slow cinematic zoom" --file ./photo.jpg

# Text-to-speech
uv run python scripts/fal.py run --intent "convert to speech" --prompt "Hello world"

# Transcribe audio
uv run python scripts/fal.py run --intent "transcribe this audio" --file ./recording.mp3

# Train a LoRA
uv run python scripts/fal.py run --intent "train a lora on these portraits" --file ./img1.jpg --file ./img2.jpg

# Check pricing before running
uv run python scripts/fal.py price --model "fal-ai/flux/dev" --model "fal-ai/kling-video/v2.6/pro/text-to-video"

# Pin a specific model (skip discovery)
uv run python scripts/fal.py run --model "fal-ai/flux/dev" --prompt "a red circle on white"

# Search documentation
uv run python scripts/fal.py docs --query "how to use image-to-video"
```

## Steering Controls

| Flag | Effect |
|------|--------|
| `--model "fal-ai/..."` | Pin a model, skip discovery |
| `--max-candidates N` | How many candidates to consider |
| `--skip-discovery` | Skip model search |
| `--skip-price` | Skip pricing lookup |
| `--skip-probe` | Skip cheap exploratory sample |
| `--budget N` | Budget hint for ranking and cost gates |
| `--yes` | Bypass expensive-run confirmation |
| `--session <id>` | Resume an existing session |
| `--set KEY=VALUE` | Override input fields (repeatable) |

## Output Presentation

**Images:** Display as markdown image links with dimensions.
```
![Generated Image](https://v3.fal.media/files/...)
1024x768 | Model: fal-ai/flux/dev
```

**Videos:** Display as clickable links with duration.
```
[View video](https://v3.fal.media/files/.../video.mp4)
Duration: 5s | Model: fal-ai/kling-video/v2.6/pro
```

**Async jobs:** Display request ID and status commands.
```
Request submitted (async).
Request ID: abc123-def456
Check: uv run python scripts/fal.py job status --model "..." --request-id "abc123-def456"
```

## Multi-Model Pipelines

For chaining multiple models into a workflow (e.g., generate image -> animate -> add audio), use the `fal-ai:fal-workflow` skill instead. It handles structured JSON pipeline authoring with validation rules.
