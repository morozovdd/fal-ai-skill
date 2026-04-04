# fal.ai Skills — Codex Installation

## Install

Clone the repository:

```bash
git clone https://github.com/morozovdd/fal-ai-skill.git ~/.codex/fal-ai-skill
```

Create a symlink so Codex discovers the skills:

```bash
# Unix/macOS
ln -s ~/.codex/fal-ai-skill ~/.agents/skills/fal-ai-skill

# Windows
mklink /J %USERPROFILE%\.agents\skills\fal-ai-skill %USERPROFILE%\.codex\fal-ai-skill
```

Restart Codex to trigger skill discovery.

## Prerequisites

- `FAL_KEY` environment variable (get one at https://fal.ai/dashboard/keys)
- bash, curl, jq

## Verify

```bash
ls -la ~/.agents/skills/fal-ai-skill/skills/fal/SKILL.md
```

## Usage

The `fal` skill activates automatically when you ask about image/video/audio/3D generation. It will discover models, present options, and guide you through the workflow.

For multi-model pipelines, the `fal-workflow` skill handles JSON pipeline authoring.
