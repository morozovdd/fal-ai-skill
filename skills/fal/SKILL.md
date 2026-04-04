---
name: fal
description: Use for fal.ai media generation and editing workflows that need model discovery, pricing, probing, refinement, session-based iteration, or final execution. Triggers on requests to generate or edit images, videos, audio, 3D assets, or to compare fal models and costs.
---

# fal Operator

This skill is a thin Codex adapter over the shared `fal` operator engine.

Use the Python CLI in this repo as the primary execution path:

```bash
uv run python scripts/fal.py run --intent "make a cinematic teaser from this image" --file ./input.jpg
```

## Default workflow

1. Discover candidate models from the user's intent unless a model is pinned.
2. Check pricing unless the user explicitly skips it.
3. Run a cheap probe when practical.
4. Pause before expensive final runs unless the user explicitly bypasses confirmation.
5. Save everything in a session file so later refinement is deterministic.

## Steering controls

- Pin a model: `--model "fal-ai/..."`.
- Ask for more candidates: `--max-candidates 8`.
- Skip discovery, pricing, or probe: `--skip-discovery`, `--skip-price`, `--skip-probe`.
- Resume a session: `--session <id-or-path>`.
- Refine from feedback: `uv run python scripts/fal.py refine --session <id> --feedback "..."`.
- Confirm an expensive final run: `uv run python scripts/fal.py final --session <id> --confirm-expensive`.

## Commands

- `run`: intent-first end-to-end operator flow
- `discover`: candidate search and ranking
- `schema`: model schema lookup
- `price`: pricing lookup and simple unit estimate
- `probe`: explicit exploratory sample
- `refine`: feedback-driven continuation
- `final`: final execution
- `job`: async status, result, or cancel
- `upload`: explicit file upload

Keep policy in the shared engine. Do not reimplement ranking or routing logic in the Codex adapter.
