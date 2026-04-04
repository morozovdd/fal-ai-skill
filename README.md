# fal Operator Engine

Agent-agnostic `fal` operator engine with a Codex skill adapter.

This repo is built around one portable Python CLI that can be used by humans or agents without MCP. Codex is the first adapter, implemented as a thin skill wrapper in [skills/fal](skills/fal).

## Setup

```bash
uv venv
export FAL_KEY=your_key_here
uv run python scripts/fal.py --help
```

The project is stdlib-only in v1, so there are no third-party runtime dependencies.

## Core workflow

```bash
uv run python scripts/fal.py run \
  --intent "make a cinematic 5s teaser from this image" \
  --file ./input.jpg
```

The operator can:

- discover candidate models
- compare pricing
- run a cheap probe
- save a reusable session
- refine based on feedback
- pause before expensive final runs

## What It Is

- A standalone `fal` operator engine
- An agent-agnostic CLI with file-based sessions
- A thin Codex skill adapter over the shared engine

## What It Is Not

- Not an MCP-first integration
- Not a bundle of model-specific wrappers
- Not tied to any one agent runtime

## Useful commands

```bash
uv run python scripts/fal.py discover --intent "stylized product photo" --max-candidates 8
uv run python scripts/fal.py schema --model "fal-ai/flux/dev"
uv run python scripts/fal.py price --model "fal-ai/flux/dev" --units 4
uv run python scripts/fal.py refine --session <session-id> --feedback "more dramatic lighting"
uv run python scripts/fal.py final --session <session-id> --confirm-expensive
```

Sessions are stored under `.fal/sessions/` by default.

## Adapter layout

- Core engine: [fal_operator](fal_operator)
- CLI wrapper: [scripts/fal.py](scripts/fal.py)
- Shared docs: [references/session-contract.md](references/session-contract.md)
- Codex adapter: [skills/fal](skills/fal)

## License

MIT
