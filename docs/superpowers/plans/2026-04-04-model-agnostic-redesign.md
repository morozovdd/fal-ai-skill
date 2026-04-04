# Model-Agnostic Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign the fal-ai-claude-code plugin from a Codex-only 16-skill bundle into a model-agnostic 2-skill plugin with multi-platform support, following agentskills.io spec patterns from the superpowers plugin.

**Architecture:** Retire 14 redundant shell-script skills. Rewrite the `fal` skill as a lean operator CLI guide. Keep `fal-workflow` for JSON pipeline authoring. Add multi-platform plugin configs, session-start hooks, and a `search_docs` command to achieve 9/9 parity with the official fal MCP.

**Tech Stack:** Python 3.10+ (stdlib only), shell (hooks), JSON (configs), Markdown (skills)

---

### Task 1: Delete Redundant Shell-Script Skills

**Files:**
- Delete: `skills/fal-generate/` (entire directory)
- Delete: `skills/fal-audio/` (entire directory)
- Delete: `skills/fal-vision/` (entire directory)
- Delete: `skills/fal-image-edit/` (entire directory)
- Delete: `skills/fal-video-edit/` (entire directory)
- Delete: `skills/fal-upscale/` (entire directory)
- Delete: `skills/fal-restore/` (entire directory)
- Delete: `skills/fal-realtime/` (entire directory)
- Delete: `skills/fal-3d/` (entire directory)
- Delete: `skills/fal-tryon/` (entire directory)
- Delete: `skills/fal-train/` (entire directory)
- Delete: `skills/fal-lip-sync/` (entire directory)
- Delete: `skills/fal-kling-o3/` (entire directory)
- Delete: `skills/fal-platform/` (entire directory)
- Delete: `skills/fal/agents/` (entire directory — Codex-specific openai.yaml)
- Delete: `skills/fal-workflow/scripts/` (entire directory — workflow JSON authored by agent directly)

- [ ] **Step 1: Delete all 14 redundant skill directories and supporting files**

```bash
rm -rf skills/fal-generate skills/fal-audio skills/fal-vision skills/fal-image-edit \
       skills/fal-video-edit skills/fal-upscale skills/fal-restore skills/fal-realtime \
       skills/fal-3d skills/fal-tryon skills/fal-train skills/fal-lip-sync \
       skills/fal-kling-o3 skills/fal-platform \
       skills/fal/agents \
       skills/fal-workflow/scripts
```

- [ ] **Step 2: Verify only fal/ and fal-workflow/ remain**

Run: `ls skills/`
Expected:
```
fal
fal-workflow
```

- [ ] **Step 3: Commit**

```bash
git add -A skills/
git commit -m "chore: retire 14 redundant shell-script skills

All capabilities (sync/async execution, file upload, model search,
pricing) are already implemented in fal_operator/. The shell scripts
were 80% redundant with fragile grep-based JSON parsing, no cost
awareness, and no session tracking."
```

---

### Task 2: Rewrite `fal` Skill

**Files:**
- Rewrite: `skills/fal/SKILL.md`

- [ ] **Step 1: Rewrite skills/fal/SKILL.md**

Replace the entire file with this content:

```markdown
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
# Full pipeline: discover → probe → final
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

For chaining multiple models into a workflow (e.g., generate image → animate → add audio), use the `fal-ai:fal-workflow` skill instead. It handles structured JSON pipeline authoring with validation rules.
```

- [ ] **Step 2: Verify the skill file is valid YAML frontmatter + markdown**

Run: `head -4 skills/fal/SKILL.md`
Expected:
```
---
name: fal
description: Use for any fal.ai task — image/video/audio/3D generation, editing, analysis, model discovery, pricing, training. Triggers on "generate", "create", "edit", "upscale", "restore", "transcribe", "train", "fal pricing", "fal models", or any media AI task.
---
```

- [ ] **Step 3: Commit**

```bash
git add skills/fal/SKILL.md
git commit -m "feat: rewrite fal skill as model-agnostic operator guide

Follows agentskills.io spec: name+description only frontmatter,
subagent-stop tag, platform-agnostic CLI instructions, Graphviz
workflow diagram, cross-reference to fal-workflow."
```

---

### Task 3: Update `fal-workflow` Skill

**Files:**
- Modify: `skills/fal-workflow/SKILL.md`

- [ ] **Step 1: Fix frontmatter — remove metadata field**

In `skills/fal-workflow/SKILL.md`, replace the frontmatter:

```yaml
---
name: fal-workflow
description: Generate production-ready fal.ai workflow JSON files. Use when user requests "create workflow", "chain models", "multi-step generation", "image to video pipeline", or complex AI generation pipelines.
metadata:
  author: fal-ai
  version: "3.0.0"
---
```

With:

```yaml
---
name: fal-workflow
description: Use when creating fal.ai multi-model pipeline workflows as JSON. Triggers on "create workflow", "chain models", "multi-step pipeline", "image to video pipeline", or complex AI generation pipelines.
---
```

- [ ] **Step 2: Add subagent-stop tag after frontmatter**

Insert immediately after the closing `---`:

```markdown

<SUBAGENT-STOP>
If you were dispatched as a subagent to execute a specific task, skip this skill.
</SUBAGENT-STOP>
```

- [ ] **Step 3: Replace hardcoded paths with operator CLI commands**

Find and replace all instances of:
- `bash /mnt/skills/user/fal-generate/scripts/search-models.sh` → `uv run python scripts/fal.py discover`
- `bash /mnt/skills/user/fal-workflow/scripts/create-workflow.sh` → remove (workflow JSON authored directly)
- `bash search-models.sh` → `uv run python scripts/fal.py discover`
- `bash get-schema.sh` → `uv run python scripts/fal.py schema`
- `./scripts/analyze.sh` → `uv run python scripts/fal.py run`
- Any remaining `/mnt/skills/` references → operator CLI equivalents

Also replace the MCP tool reference:
- `search_models` MCP tool → `uv run python scripts/fal.py discover` or `uv run python scripts/fal.py schema`

At the bottom, replace:
```markdown
Use `search-models.sh` or `search_models` MCP tool to discover current models.
```
With:
```markdown
Use `uv run python scripts/fal.py discover --query "model name"` to discover current models, or `uv run python scripts/fal.py schema --model "fal-ai/model-id"` for exact parameters.
```

- [ ] **Step 4: Verify no hardcoded paths remain**

Run: `grep -r '/mnt/skills\|search-models\.sh\|get-schema\.sh\|create-workflow\.sh' skills/fal-workflow/`
Expected: No output (no matches).

- [ ] **Step 5: Commit**

```bash
git add skills/fal-workflow/
git commit -m "fix: update fal-workflow to agentskills.io spec

Remove non-standard metadata frontmatter, add subagent-stop tag,
replace all hardcoded /mnt/skills paths with operator CLI commands."
```

---

### Task 4: Add `search_docs` to Operator Engine

**Files:**
- Modify: `fal_operator/api.py`
- Modify: `fal_operator/cli.py`
- Test: `tests/test_fal_operator.py`

- [ ] **Step 1: Write the failing test for search_docs**

Add to `tests/test_fal_operator.py`:

```python
from unittest.mock import patch, MagicMock

class DocsTests(unittest.TestCase):
    def test_search_docs_filters_by_query(self) -> None:
        fake_content = """# fal Docs
- [LoRA Training Guide](https://fal.ai/docs/guides/lora-training)
- [Queue API Reference](https://fal.ai/docs/api/queue)
- [Flux Model Guide](https://fal.ai/docs/guides/flux-lora)
- [Account Setup](https://fal.ai/docs/setup/account)
"""
        api = FalAPI.__new__(FalAPI)
        api.api_key = "fake"
        api.timeout = 10
        with patch.object(api, '_fetch_text', return_value=fake_content):
            results = api.search_docs("lora")
        titles = [r["title"] for r in results]
        self.assertIn("LoRA Training Guide", titles)
        self.assertIn("Flux Model Guide", titles)
        self.assertNotIn("Account Setup", titles)

    def test_search_docs_returns_empty_for_no_match(self) -> None:
        fake_content = "# fal Docs\n- [Queue API](https://fal.ai/docs/api/queue)\n"
        api = FalAPI.__new__(FalAPI)
        api.api_key = "fake"
        api.timeout = 10
        with patch.object(api, '_fetch_text', return_value=fake_content):
            results = api.search_docs("nonexistent-topic-xyz")
        self.assertEqual(results, [])
```

Also add `FalAPI` to the imports at the top of the test file:

```python
from fal_operator.api import FalAPI, load_fal_key
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run python -m pytest tests/test_fal_operator.py::DocsTests -v`
Expected: FAIL with `AttributeError: 'FalAPI' object has no attribute 'search_docs'` or similar.

- [ ] **Step 3: Implement search_docs in api.py**

Add to `fal_operator/api.py`, inside the `FalAPI` class, after the `cancel_job` method:

```python
    DOCS_URL = "https://fal.ai/docs/llms.txt"

    def search_docs(self, query: str, *, limit: int = 10) -> list[dict[str, Any]]:
        """Search fal documentation by keyword matching against the docs index."""
        text = self._fetch_text(self.DOCS_URL)
        query_lower = query.lower()
        query_terms = query_lower.split()
        results: list[dict[str, Any]] = []
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("- ["):
                continue
            # Parse markdown link: - [Title](URL)
            bracket_end = line.find("](")
            if bracket_end == -1:
                continue
            title = line[3:bracket_end]
            paren_end = line.find(")", bracket_end + 2)
            if paren_end == -1:
                continue
            url = line[bracket_end + 2:paren_end]
            title_lower = title.lower()
            url_lower = url.lower()
            if any(term in title_lower or term in url_lower for term in query_terms):
                results.append({"title": title, "url": url})
                if len(results) >= limit:
                    break
        return results

    def _fetch_text(self, url: str) -> str:
        request = Request(url, headers=self._headers(), method="GET")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return response.read().decode("utf-8")
        except (HTTPError, URLError) as exc:
            raise FalAPIError(f"Failed to fetch {url}: {exc}") from exc
```

Note: `DOCS_URL` is defined at the top of the code block above as a class attribute — place it alongside the other URL constants (`MODELS_BASE`, `QUEUE_BASE`, etc.) at the top of the `FalAPI` class.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run python -m pytest tests/test_fal_operator.py::DocsTests -v`
Expected: PASS (both tests).

- [ ] **Step 5: Add `docs` command to CLI**

In `fal_operator/cli.py`, inside `build_parser()`, after the `final` subparser block (before `return parser`), add:

```python
    docs = subparsers.add_parser("docs", help="Search fal documentation.")
    docs.add_argument("--query", required=True, help="Search query for fal docs.")
    docs.add_argument("--limit", type=int, default=10, help="Max results to return.")
```

In `handle_command()`, add a new handler block after the `if args.command == "schema":` block:

```python
    if args.command == "docs":
        api = FalAPI()
        results = api.search_docs(args.query, limit=args.limit)
        return {"ok": True, "command": "docs", "query": args.query, "results": results}
```

In the `emit()` function, add a handler for docs output before the `if payload.get("candidates"):` block:

```python
    if payload.get("results") and payload.get("command") == "docs":
        print("Documentation results:")
        for entry in payload["results"]:
            print(f"  {entry['title']}")
            print(f"    {entry['url']}")
```

- [ ] **Step 6: Run all tests**

Run: `uv run python -m pytest tests/ -v`
Expected: All tests PASS.

- [ ] **Step 7: Commit**

```bash
git add fal_operator/api.py fal_operator/cli.py tests/test_fal_operator.py
git commit -m "feat: add search_docs command for fal documentation search

Fetches and searches the fal docs index (llms.txt) by keyword.
Achieves 9/9 parity with official fal MCP tools."
```

---

### Task 5: Create Multi-Platform Plugin Configs

**Files:**
- Create: `.claude-plugin/plugin.json`
- Create: `.claude-plugin/marketplace.json`
- Create: `.cursor-plugin/plugin.json`
- Create: `.codex/INSTALL.md`
- Create: `GEMINI.md`
- Create: `AGENTS.md`

- [ ] **Step 1: Create .claude-plugin/plugin.json**

```json
{
  "name": "fal-ai",
  "description": "Intent-first fal.ai operator: discover, probe, refine, and run 1000+ AI models with cost awareness",
  "version": "3.1.0",
  "author": {
    "name": "fal-ai"
  },
  "homepage": "https://fal.ai",
  "repository": "https://github.com/fal-ai/claude-code",
  "license": "MIT",
  "keywords": [
    "fal", "ai", "image", "video", "audio", "3d",
    "generation", "editing", "workflow"
  ]
}
```

- [ ] **Step 2: Create .claude-plugin/marketplace.json**

```json
{
  "name": "fal-ai-dev",
  "description": "Development marketplace for fal.ai operator skills",
  "plugins": [
    {
      "name": "fal-ai",
      "source": "./"
    }
  ]
}
```

- [ ] **Step 3: Create .cursor-plugin/plugin.json**

```bash
mkdir -p .cursor-plugin
```

```json
{
  "name": "fal-ai",
  "description": "Intent-first fal.ai operator: discover, probe, refine, and run 1000+ AI models",
  "version": "3.1.0",
  "skills": "./skills/",
  "hooks": "./hooks/hooks-cursor.json"
}
```

- [ ] **Step 4: Create .codex/INSTALL.md**

```bash
mkdir -p .codex
```

```markdown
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
```

- [ ] **Step 5: Create GEMINI.md**

```markdown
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
```

- [ ] **Step 6: Create AGENTS.md**

```markdown
# fal.ai Operator

See CLAUDE.md for project instructions. For skill usage, read `skills/fal/SKILL.md`.
```

- [ ] **Step 7: Verify all config files are valid JSON**

Run: `python3 -c "import json; [json.load(open(f)) for f in ['.claude-plugin/plugin.json', '.claude-plugin/marketplace.json', '.cursor-plugin/plugin.json']]; print('All valid')"`
Expected: `All valid`

- [ ] **Step 8: Commit**

```bash
git add .claude-plugin/ .cursor-plugin/ .codex/ GEMINI.md AGENTS.md
git commit -m "feat: add multi-platform plugin configs

Support Claude Code, Cursor, Codex, and Gemini CLI.
Follows agentskills.io spec and superpowers patterns."
```

---

### Task 6: Create Session-Start Hook

**Files:**
- Create: `hooks/hooks.json`
- Create: `hooks/hooks-cursor.json`
- Create: `hooks/session-start` (executable shell script)

- [ ] **Step 1: Create hooks directory and hooks.json**

```bash
mkdir -p hooks
```

`hooks/hooks.json`:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|clear|compact",
        "hooks": [
          {
            "type": "command",
            "command": "\"${CLAUDE_PLUGIN_ROOT}/hooks/session-start\"",
            "async": false
          }
        ]
      }
    ]
  }
}
```

- [ ] **Step 2: Create hooks-cursor.json**

`hooks/hooks-cursor.json`:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|clear|compact",
        "hooks": [
          {
            "type": "command",
            "command": "\"${CURSOR_PLUGIN_ROOT}/hooks/session-start\"",
            "async": false
          }
        ]
      }
    ]
  }
}
```

- [ ] **Step 3: Create hooks/session-start script**

`hooks/session-start`:

```bash
#!/usr/bin/env bash
set -euo pipefail

CONTEXT="fal.ai operator skills available. Use the 'fal' skill for image/video/audio/3D generation, editing, analysis, model discovery, pricing, and training. Use 'fal-workflow' for multi-model JSON pipeline authoring. Requires: Python 3.10+, uv, FAL_KEY."

# Detect platform and emit appropriate format
if [ -n "${CURSOR_PLUGIN_ROOT:-}" ]; then
    # Cursor format
    cat <<EOF
{"additional_context": "$CONTEXT"}
EOF
elif [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
    # Claude Code format
    cat <<EOF
{"hookSpecificOutput": {"additionalContext": "$CONTEXT"}}
EOF
elif [ -n "${COPILOT_CLI:-}" ]; then
    # Copilot CLI format
    cat <<EOF
{"additionalContext": "$CONTEXT"}
EOF
else
    # Generic fallback
    cat <<EOF
{"additionalContext": "$CONTEXT"}
EOF
fi
```

- [ ] **Step 4: Make the hook executable**

```bash
chmod +x hooks/session-start
```

- [ ] **Step 5: Test the hook runs without errors**

Run: `CLAUDE_PLUGIN_ROOT=. ./hooks/session-start`
Expected: JSON output with `hookSpecificOutput.additionalContext` containing the fal skills description.

- [ ] **Step 6: Commit**

```bash
git add hooks/
git commit -m "feat: add session-start hook with platform detection

Injects fal skill context at session start. Detects Claude Code,
Cursor, and Copilot CLI via environment variables."
```

---

### Task 7: Update README

**Files:**
- Rewrite: `README.md`

- [ ] **Step 1: Rewrite README.md**

```markdown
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
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: rewrite README for model-agnostic positioning

Reflects new 2-skill structure, multi-platform support, and
value proposition vs official fal MCP."
```

---

### Task 8: Update .gitignore

**Files:**
- Modify: `.gitignore`

- [ ] **Step 1: Ensure .gitignore covers new directories**

Read the current `.gitignore` and ensure these entries exist (add any that are missing):

```
.venv/
__pycache__/
*.pyc
.fal/
.env
.env.local
```

- [ ] **Step 2: Commit if changed**

```bash
git add .gitignore
git commit -m "chore: update gitignore for new project structure"
```

---

### Task 9: Final Verification

- [ ] **Step 1: Verify project structure**

Run: `find . -not -path './.git/*' -not -path './.venv/*' -not -path './.fal/*' -not -path './__pycache__/*' -type f | sort`

Expected structure should show:
- `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`
- `.cursor-plugin/plugin.json`
- `.codex/INSTALL.md`
- `AGENTS.md`, `GEMINI.md`, `README.md`
- `hooks/hooks.json`, `hooks/hooks-cursor.json`, `hooks/session-start`
- `skills/fal/SKILL.md`, `skills/fal-workflow/SKILL.md`, `skills/fal-workflow/references/*.md`
- `fal_operator/*.py`, `scripts/fal.py`, `tests/*.py`
- NO files under `skills/fal-generate/`, `skills/fal-audio/`, etc.

- [ ] **Step 2: Run all tests**

Run: `uv run python -m pytest tests/ -v`
Expected: All tests PASS.

- [ ] **Step 3: Verify no dangling references to deleted skills**

Run: `grep -r 'fal-generate\|fal-audio\|fal-vision\|fal-image-edit\|fal-video-edit\|fal-upscale\|fal-restore\|fal-realtime\|fal-3d\|fal-tryon\|fal-train\|fal-lip-sync\|fal-kling-o3\|fal-platform\|/mnt/skills' --include='*.md' --include='*.json' --include='*.py' .`
Expected: No matches (or only in this plan/spec file and git history).

- [ ] **Step 4: Verify all JSON configs are valid**

Run: `python3 -c "import json, pathlib; [json.loads(p.read_text()) for p in pathlib.Path('.').rglob('*.json') if '.git' not in str(p) and '.venv' not in str(p) and '.fal' not in str(p)]; print('All JSON valid')"`
Expected: `All JSON valid`

- [ ] **Step 5: Test CLI help**

Run: `uv run python scripts/fal.py --help`
Expected: Shows all commands including `docs`.

- [ ] **Step 6: Test hook execution**

Run: `CLAUDE_PLUGIN_ROOT=. bash hooks/session-start`
Expected: Valid JSON output.
