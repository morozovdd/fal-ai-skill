# fal-ai-claude-code: Model-Agnostic Redesign

## Context

The fal-ai-claude-code plugin was built as a Codex-first skill adapter with 16 separate skills and 26 shell scripts. Analysis against the superpowers plugin (the gold standard for Claude Code skills) revealed fundamental issues:

1. **26 shell scripts are ~80% redundant** with the operator engine — they reimplement the same API calls with fragile grep-based JSON parsing
2. **Plugin is Codex-only** — no support for Claude Code, Cursor, Gemini CLI, Copilot CLI, or OpenCode
3. **Skill structure doesn't follow the agentskills.io spec** — non-standard frontmatter, no subagent-stop tags, hardcoded platform-specific paths
4. **16 skills is 14 too many** — the operator engine already handles model routing via `classify_task()` + `rank_candidates()`

The official fal MCP server provides 9 tools. Our operator engine covers 8/9 (missing `search_docs`), and adds intelligent workflow features the MCP doesn't have: session persistence, probe/refinement, cost-aware execution.

**Goal:** Redesign the plugin to be model-agnostic, well-structured, and properly positioned as the complement to the official fal MCP — providing an intelligent workflow layer and universal CLI.

## Value Proposition

| What we provide | Why it matters |
|---|---|
| Intelligent workflow (discover→probe→refine→final) | Official MCP is stateless; we add cost-aware statefulness |
| Universal CLI (Python, no MCP dependency) | Works on any platform with Python, not just MCP-compatible ones |
| fal Workflows JSON authoring | Structured pipeline creation with validation rules |

---

## Change 1: Retire 14 Shell-Script Skills

**Delete entirely** (all contents — SKILL.md + scripts/):
- `skills/fal-generate/`
- `skills/fal-audio/`
- `skills/fal-vision/`
- `skills/fal-image-edit/`
- `skills/fal-video-edit/`
- `skills/fal-upscale/`
- `skills/fal-restore/`
- `skills/fal-realtime/`
- `skills/fal-3d/`
- `skills/fal-tryon/`
- `skills/fal-train/`
- `skills/fal-lip-sync/`
- `skills/fal-kling-o3/`
- `skills/fal-platform/`

**Why:** Every capability these provide (sync/async execution, file upload, model search, pricing) is already implemented better in `fal_operator/`. The shell scripts add 500+ lines of duplicated, fragile curl+grep code with no cost awareness, no session tracking, and inconsistent behavior.

**Keep:**
- `skills/fal/` — rewrite as the single operator skill
- `skills/fal-workflow/` — fundamentally different task (JSON authoring, not API calls)

---

## Change 2: Rewrite `fal` Skill

**File:** `skills/fal/SKILL.md`

Replace the current 46-line Codex-specific adapter with a ~80-100 line model-agnostic skill following the agentskills.io spec.

### Frontmatter (strict: name + description only)

```yaml
---
name: fal
description: Use for any fal.ai task — image/video/audio/3D generation, editing, analysis, model discovery, pricing, training. Triggers on "generate", "create", "edit", "upscale", "restore", "transcribe", "train", "fal pricing", "fal models", or any media AI task.
---
```

**Changes from current:**
- Remove `metadata: { author, version }` — non-standard per agentskills.io spec
- Description follows "Use when/for..." trigger-only pattern (never summarize workflow)

### Content Structure

1. `<SUBAGENT-STOP>` tag — skip skill if dispatched as subagent
2. One-line overview
3. Prerequisites section (Python 3.10+, uv, FAL_KEY)
4. Core workflow as Graphviz `dot` flowchart (discover→probe→refine→final)
5. Command reference table (run, discover, schema, price, probe, refine, final, job, upload)
6. Common usage examples (6-8 patterns covering image, video, audio, 3D, training, pricing)
7. Platform invocation section (how to call CLI on each platform)
8. Output presentation guide (images as markdown, videos as links, async as request IDs)
9. Cross-reference to `fal-workflow` for pipeline authoring

### Delete

- `skills/fal/agents/openai.yaml` — Codex-specific, replaced by `.codex/INSTALL.md`

---

## Change 3: Update `fal-workflow` Skill

**File:** `skills/fal-workflow/SKILL.md`

Minimal changes to conform to spec:

1. Remove `metadata: { author, version }` from frontmatter
2. Add `<SUBAGENT-STOP>` tag at top of content
3. Replace all `/mnt/skills/user/fal-*/scripts/` paths with operator CLI equivalents:
   - `bash search-models.sh` → `uv run python scripts/fal.py discover`
   - `bash get-schema.sh` → `uv run python scripts/fal.py schema`
4. Remove `skills/fal-workflow/scripts/` directory entirely — workflow JSON is authored by the agent directly following the rules in SKILL.md, no shell script needed
5. Keep `references/` directory (MODELS.md, PATTERNS.md, EXAMPLES.md, WORKFLOWS.md) unchanged

---

## Change 4: Multi-Platform Plugin Configuration

### `.claude-plugin/plugin.json` (restore + update)

```json
{
  "name": "fal-ai",
  "description": "Intent-first fal.ai operator: discover, probe, refine, and run 1000+ AI models with cost awareness",
  "version": "3.1.0",
  "author": { "name": "fal-ai" },
  "homepage": "https://fal.ai",
  "repository": "https://github.com/fal-ai/claude-code",
  "license": "MIT",
  "keywords": ["fal", "ai", "image", "video", "audio", "3d", "generation", "editing", "workflow"]
}
```

### `.claude-plugin/marketplace.json` (restore)

```json
{
  "name": "fal-ai-dev",
  "description": "Development marketplace for fal.ai operator skills",
  "plugins": [{ "name": "fal-ai", "source": "./" }]
}
```

### `.cursor-plugin/plugin.json` (new)

```json
{
  "name": "fal-ai",
  "description": "Intent-first fal.ai operator: discover, probe, refine, and run 1000+ AI models",
  "version": "3.1.0",
  "skills": "./skills/",
  "hooks": "./hooks/hooks-cursor.json"
}
```

### `.codex/INSTALL.md` (new)

Fetch-and-follow pattern: instructs Codex to read the `fal` skill and follow it.

### `GEMINI.md` (new)

Loads `fal` skill content and provides Gemini-specific tool mapping (activate_skill, etc.)

### `AGENTS.md` (new)

Points to CLAUDE.md for Codex compatibility.

---

## Change 5: Session-Start Hook

### `hooks/hooks.json` (new — Claude Code)

```json
{
  "hooks": {
    "SessionStart": [{
      "matcher": "startup|clear|compact",
      "hooks": [{
        "type": "command",
        "command": "\"${CLAUDE_PLUGIN_ROOT}/hooks/session-start\"",
        "async": false
      }]
    }]
  }
}
```

### `hooks/hooks-cursor.json` (new — Cursor)

Same structure with Cursor-specific output format.

### `hooks/session-start` (new — shell script)

Platform detection via environment variables:
- `CLAUDE_PLUGIN_ROOT` → Claude Code JSON format
- `CURSOR_PLUGIN_ROOT` → Cursor JSON format
- `COPILOT_CLI` → Copilot CLI JSON format

Injects brief context: available skills and how to invoke them.

---

## Change 6: Operator Engine — Add `search_docs`

**File:** `fal_operator/api.py` — add `search_docs()` method
**File:** `fal_operator/cli.py` — add `docs` command

```bash
uv run python scripts/fal.py docs --query "how to use flux lora"
```

This closes the final gap with the official MCP (9/9 tool coverage).

---

## Change 7: Update README

Rewrite `README.md` to reflect:
- Model-agnostic positioning (not "Codex adapter")
- Value proposition vs official fal MCP
- Multi-platform installation instructions
- Two skills: `fal` (operator) + `fal-workflow` (pipeline authoring)
- Prerequisites: Python 3.10+, uv, FAL_KEY

---

## Change 8: Update Tests

- Remove any test references to deleted skills/scripts
- Add test for `search_docs` API method
- Verify CLI `docs` command works

---

## Files to Create

| File | Purpose |
|---|---|
| `.claude-plugin/plugin.json` | Claude Code plugin config |
| `.claude-plugin/marketplace.json` | Dev marketplace config |
| `.cursor-plugin/plugin.json` | Cursor plugin config |
| `.codex/INSTALL.md` | Codex install instructions |
| `GEMINI.md` | Gemini CLI integration |
| `AGENTS.md` | Codex CLAUDE.md pointer |
| `hooks/hooks.json` | Claude Code hooks |
| `hooks/hooks-cursor.json` | Cursor hooks |
| `hooks/session-start` | Platform-detecting session start script |

## Files to Modify

| File | Change |
|---|---|
| `skills/fal/SKILL.md` | Full rewrite — model-agnostic operator skill |
| `skills/fal-workflow/SKILL.md` | Fix frontmatter, add subagent-stop, remove hardcoded paths |
| `fal_operator/api.py` | Add `search_docs()` method |
| `fal_operator/cli.py` | Add `docs` command |
| `README.md` | Rewrite for model-agnostic positioning |
| `tests/test_fal_operator.py` | Add search_docs test, clean references to deleted skills |
| `.gitignore` | Add any new patterns if needed |

## Files to Delete

| File/Directory | Reason |
|---|---|
| `skills/fal-generate/` | Redundant with operator engine |
| `skills/fal-audio/` | Redundant with operator engine |
| `skills/fal-vision/` | Redundant with operator engine |
| `skills/fal-image-edit/` | Redundant with operator engine |
| `skills/fal-video-edit/` | Redundant with operator engine |
| `skills/fal-upscale/` | Redundant with operator engine |
| `skills/fal-restore/` | Redundant with operator engine |
| `skills/fal-realtime/` | Redundant with operator engine |
| `skills/fal-3d/` | Redundant with operator engine |
| `skills/fal-tryon/` | Redundant with operator engine |
| `skills/fal-train/` | Redundant with operator engine |
| `skills/fal-lip-sync/` | Redundant with operator engine |
| `skills/fal-kling-o3/` | Redundant with operator engine |
| `skills/fal-platform/` | Redundant with operator engine |
| `skills/fal/agents/openai.yaml` | Codex-specific, replaced by .codex/INSTALL.md |
| `skills/fal-workflow/scripts/` | Workflow JSON is authored by agent directly, no script needed |

---

## Verification Plan

1. **Plugin loads on Claude Code:** Install plugin, verify both skills appear in `Skill` tool
2. **Session-start hook fires:** Start new session, verify context injection
3. **`fal` skill works end-to-end:**
   - `uv run python scripts/fal.py run --intent "generate a sunset photo"` → discover, probe, final
   - `uv run python scripts/fal.py price --model "fal-ai/flux/dev"` → pricing output
   - `uv run python scripts/fal.py docs --query "flux lora"` → documentation results
4. **`fal-workflow` skill works:** Create a simple text-to-image workflow JSON
5. **Tests pass:** `uv run python -m pytest tests/`
6. **Multi-platform configs validate:** Check JSON syntax in all plugin configs
7. **No dangling references:** Grep for deleted skill names, `/mnt/skills/`, hardcoded paths
