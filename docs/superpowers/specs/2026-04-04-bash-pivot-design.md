# fal-ai-claude-code: Bash Pivot Design

## Context

After implementing the model-agnostic redesign (Python operator CLI + 2 skills), research revealed that relying on Python is wrong for the skill ecosystem:

- **Every popular skill plugin uses zero-dependency execution** (pure instructions or bash/curl scripts)
- **The official fal MCP already provides 9 hosted API tools** with zero install
- **The Python operator engine reimplements API calls** the agent can make via bash/curl
- **The orchestration logic** (discover→probe→refine→final, task classification, cost gates) is exactly what LLM agents do natively — encoding it in Python duplicates the agent's core capability

**Decision:** Pivot to bash/curl scripts for API calls, with workflow intelligence in SKILL.md instructions. Remove the Python operator engine entirely.

## Value Proposition

| What we provide | Why it matters |
|---|---|
| Intelligent workflow instructions | Agent follows discover→probe→refine→final pattern guided by SKILL.md |
| Zero-dependency bash scripts | Works anywhere with bash + curl + jq. No Python, no venv, no package manager |
| Multi-model pipeline authoring | fal-workflow skill teaches JSON pipeline structure |
| Multi-platform plugin | Claude Code, Cursor, Codex, Gemini CLI |

## Architecture

```
SKILL.md (the brain)          Scripts (the hands)
┌─────────────────────┐       ┌──────────────────┐
│ Workflow instructions│──────>│ search.sh         │
│ Task classification  │       │ schema.sh         │
│ Cost gates           │       │ pricing.sh        │
│ Probe reduction      │       │ run.sh            │
│ Output formatting    │       │ queue.sh          │
│ Refinement loop      │       │ upload.sh         │
└─────────────────────┘       │ docs.sh           │
                              └──────────────────┘
                                      │
                              ┌──────────────────┐
                              │ lib/common.sh     │
                              │ (auth, http, jq)  │
                              └──────────────────┘
```

The agent reads SKILL.md to know WHEN and WHY to call each script. The scripts handle HOW (API details, auth, error handling). The agent never constructs raw curl commands or remembers API URLs.

---

## Change 1: Remove Python Operator Engine

**Delete entirely:**
- `fal_operator/` (api.py, cli.py, policy.py, session.py, __init__.py)
- `scripts/fal.py`
- `tests/test_fal_operator.py`
- `pyproject.toml`
- `uv.lock`

**Why:** The Python engine reimplements API calls that bash/curl handles directly, and encodes orchestration logic that the LLM agent performs natively. Zero-dependency bash scripts are the ecosystem standard.

---

## Change 2: Remove Static Reference Files

**Delete entirely:**
- `skills/fal-workflow/references/` (MODELS.md, PATTERNS.md, EXAMPLES.md, WORKFLOWS.md)
- `references/` (session-contract.md, decision-policy.md)

**Why:** Static model IDs, pricing data, and workflow examples go stale. The agent discovers everything dynamically via scripts (search.sh, schema.sh, pricing.sh). The workflow SKILL.md teaches only JSON structure rules — no hardcoded model data.

---

## Change 3: Create Shared Library (`skills/fal/lib/common.sh`)

Sourced by all 7 scripts. Provides:

### Dependency Check
```bash
fal_check_deps()
```
Verifies `curl` and `jq` are available. Prints install instructions if missing.

### Authentication
```bash
fal_require_key()
```
Loads FAL_KEY from environment or `.env` file (checks CWD, then script parent dirs). Exits with helpful error if not found.

### HTTP Helpers
```bash
fal_get "$url"                     # GET with auth, returns JSON body
fal_post "$url" "$json_payload"    # POST with auth+content-type, returns JSON body
fal_put "$url"                     # PUT with auth, returns JSON body
```
All three:
- Add `Authorization: Key $FAL_KEY` header
- Check HTTP status code (curl `-w '%{http_code}'` + `-o` to temp file)
- On 4xx/5xx: extract error message via jq, print to stderr, exit 1
- On success: return JSON body to stdout

### Output
```bash
fal_output "$json"    # Pretty-prints via jq (or raw if --json flag set)
fal_error "$message"  # Prints to stderr and exits 1
```

### Constants
```bash
FAL_API_BASE="https://api.fal.ai/v1"
FAL_RUN_BASE="https://fal.run"
FAL_QUEUE_BASE="https://queue.fal.run"
FAL_OPENAPI_BASE="https://fal.ai/api/openapi/queue/openapi.json"
FAL_DOCS_URL="https://fal.ai/docs/llms.txt"
FAL_STORAGE_TOKEN_URL="https://rest.alpha.fal.ai/storage/auth/token?storage_type=fal-cdn-v3"
```

---

## Change 4: Create 7 Bash Scripts (`skills/fal/scripts/`)

### 4.1 `search.sh` — Model Discovery

```
bash scripts/search.sh --query "flux" --category "text-to-image" --limit 5
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--query` | No | - | Search query |
| `--category` | No | - | Model category filter |
| `--limit` | No | 10 | Max results |
| `--json` | No | - | Raw JSON output |

**API:** `GET https://api.fal.ai/v1/models?q=...&category=...&limit=...&include_pricing=true`

**Output (human):**
```
1. fal-ai/flux/dev [text-to-image] $0.025/image
2. fal-ai/flux-pro [text-to-image] $0.05/image
```

**Output (--json):** Raw API response.

### 4.2 `schema.sh` — Model Schema Lookup

```
bash scripts/schema.sh --model "fal-ai/flux/dev"
bash scripts/schema.sh --model "fal-ai/flux/dev" --input
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--model` | Yes | - | Model endpoint ID |
| `--input` | No | - | Show only input schema |
| `--json` | No | - | Raw JSON output |

**API:** `GET https://fal.ai/api/openapi/queue/openapi.json?endpoint_id=...`

### 4.3 `pricing.sh` — Pricing Lookup

```
bash scripts/pricing.sh --model "fal-ai/flux/dev"
bash scripts/pricing.sh --model "fal-ai/flux/dev" --model "fal-ai/kling-video/v2.6/pro/text-to-video"
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--model` | Yes | - | Model endpoint ID (repeatable) |
| `--json` | No | - | Raw JSON output |

**API:** `GET https://api.fal.ai/v1/models/pricing?endpoint_id=...`

### 4.4 `run.sh` — Synchronous Model Execution

```
bash scripts/run.sh --model "fal-ai/flux/dev" --prompt "a sunset"
bash scripts/run.sh --model "fal-ai/flux/dev" --prompt "zoom in" --image-url "https://..."
bash scripts/run.sh --model "fal-ai/flux/dev" --prompt "zoom in" --file ./photo.jpg
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--model` | Yes | - | Model endpoint ID |
| `--prompt` | No | - | Text prompt |
| `--image-url` | No | - | Input image URL |
| `--audio-url` | No | - | Input audio URL |
| `--video-url` | No | - | Input video URL |
| `--file` | No | - | Local file (auto-uploads via upload.sh) |
| `--set KEY=VALUE` | No | - | Set any input field (repeatable) |
| `--json` | No | - | Raw JSON output |

**API:** `POST https://fal.run/{model}` with JSON body.

**Auto-upload:** If `--file` is provided, calls `upload.sh` first, then maps the resulting URL to the appropriate input field based on content type (image → `image_url`, audio → `audio_url`, video → `video_url`).

### 4.5 `queue.sh` — Async Job Lifecycle

```
bash scripts/queue.sh submit --model "fal-ai/kling-video/..." --prompt "..."
bash scripts/queue.sh status --model "fal-ai/..." --request-id "abc123"
bash scripts/queue.sh result --model "fal-ai/..." --request-id "abc123"
bash scripts/queue.sh cancel --model "fal-ai/..." --request-id "abc123"
bash scripts/queue.sh wait --model "fal-ai/..." --request-id "abc123" --timeout 600
```

Subcommands:
- `submit` — POST to queue, return request_id
- `status` — GET job status (IN_QUEUE, IN_PROGRESS, COMPLETED, FAILED)
- `result` — GET completed job result
- `cancel` — PUT to cancel queued job
- `wait` — Poll status until COMPLETED or timeout (default 600s, poll every 3s)

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--model` | Yes | - | Model endpoint ID |
| `--request-id` | For status/result/cancel/wait | - | Job request ID |
| `--prompt` | For submit | - | Text prompt |
| `--file` | For submit | - | Local file (auto-uploads) |
| `--set KEY=VALUE` | For submit | - | Set any input field (repeatable) |
| `--timeout` | For wait | 600 | Max seconds to wait |
| `--poll-interval` | For wait | 3 | Seconds between polls |
| `--json` | No | - | Raw JSON output |

### 4.6 `upload.sh` — File Upload

```
bash scripts/upload.sh --file ./photo.jpg
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--file` | Yes | - | Path to local file |
| `--json` | No | - | Raw JSON output |

**Two-step process:**
1. `POST https://rest.alpha.fal.ai/storage/auth/token?storage_type=fal-cdn-v3` → get upload token + base_url
2. `POST {base_url}/files/upload` with Bearer token and file data → get access_url

**Output (human):** `https://v3.fal.media/files/.../photo.jpg`
**Output (--json):** `{"url": "...", "content_type": "...", "file_name": "..."}`

### 4.7 `docs.sh` — Documentation Search

```
bash scripts/docs.sh --query "flux lora training"
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--query` | Yes | - | Search terms |
| `--limit` | No | 10 | Max results |
| `--json` | No | - | Raw JSON output |

**How it works:** Fetches `https://fal.ai/docs/llms.txt`, filters lines matching `- [Title](URL)` by query terms (case-insensitive, matches against title and URL).

---

## Change 5: Rewrite `fal` SKILL.md — Workflow Intelligence

The SKILL.md becomes the brain. It encodes the workflow logic that was in Python as agent instructions.

**Target: ~120-150 lines.**

### Key Sections

**Prerequisites:** bash, curl, jq, FAL_KEY

**Workflow Diagram** (Graphviz dot):
```
Intent → Discover → Compare pricing → Probe (cheap) → Review → Refine or Final
```

**Script Reference Table:** All 7 scripts with key flags.

**Workflow Instructions** (NEW — this is the intelligence layer):

1. **Always discover first.** Never assume model IDs. Use `search.sh` to find candidates.
2. **Task classification guide:**

| User intent contains | Category | Search flags |
|---------------------|----------|-------------|
| "generate image", "photo", "illustration" | text-to-image | `--category text-to-image` |
| "video from image", file + "animate" | image-to-video | `--category image-to-video` |
| "generate video", "clip" | text-to-video | `--category text-to-video` |
| "edit image", "style transfer", "remove" | image-to-image | `--category image-to-image` |
| "speech", "voice", "read aloud" | text-to-speech | `--category text-to-speech` |
| "transcribe", "speech to text" | speech-to-text | `--category speech-to-text` |

3. **Probe reduction rules:** For probes, set: `num_images=1`, `duration` ≤ 3s, `resolution=720p`, halve `num_inference_steps`.
4. **Cost gate:** If pricing shows > $0.10/image or > $0.50/second, confirm with user before final run.
5. **Async detection:** Use `queue.sh` instead of `run.sh` for: video generation, training jobs, any task with duration > 10s.
6. **Refinement:** If user gives feedback, adjust parameters and re-probe. Don't re-discover unless user asks to try a different model.

**Common usage patterns:** 6-8 examples.

**Output presentation:** How to display images (markdown), videos (links), async jobs (request IDs).

---

## Change 6: Update `fal-workflow` SKILL.md

Remove references to `references/` directory files. The agent discovers models dynamically:
- Replace "See references/MODELS.md for model configs" with "Use `search.sh` and `schema.sh` to discover current models and their parameters"
- Keep all JSON structure rules (node types, variable references, dependencies, validation checklist) — these don't go stale

---

## Change 7: Update README, Configs, Hook

- **README.md** — remove all Python/uv references, document bash/curl/jq prereqs
- **`.codex/INSTALL.md`** — same: bash/curl/jq instead of Python/uv
- **`GEMINI.md`** — same
- **`hooks/session-start`** — update context message to mention bash prereqs
- **Plugin configs** (.claude-plugin/, .cursor-plugin/) — unchanged

---

## File Summary

### Files to Create
| File | Purpose |
|---|---|
| `skills/fal/lib/common.sh` | Shared auth, HTTP, jq helpers |
| `skills/fal/scripts/search.sh` | Model discovery |
| `skills/fal/scripts/schema.sh` | Model schema lookup |
| `skills/fal/scripts/pricing.sh` | Pricing lookup |
| `skills/fal/scripts/run.sh` | Sync model execution |
| `skills/fal/scripts/queue.sh` | Async job lifecycle |
| `skills/fal/scripts/upload.sh` | File upload (2-step auth) |
| `skills/fal/scripts/docs.sh` | Documentation search |

### Files to Modify
| File | Change |
|---|---|
| `skills/fal/SKILL.md` | Full rewrite — workflow instructions + bash script docs |
| `skills/fal-workflow/SKILL.md` | Remove references to deleted reference files |
| `README.md` | Remove Python/uv, document bash/curl/jq |
| `.codex/INSTALL.md` | Same |
| `GEMINI.md` | Same |
| `hooks/session-start` | Update prereqs in context message |

### Files to Delete
| File/Directory | Reason |
|---|---|
| `fal_operator/` | Python engine replaced by bash scripts |
| `scripts/fal.py` | Python CLI replaced by bash scripts |
| `tests/test_fal_operator.py` | Python tests no longer needed |
| `pyproject.toml` | No Python dependency |
| `uv.lock` | No Python dependency |
| `skills/fal-workflow/references/` | Static data goes stale; agent discovers dynamically |
| `references/` | Session contract and decision policy no longer apply (no sessions) |

---

## Verification Plan

1. **Dependency check:** `common.sh` detects missing curl/jq with helpful messages
2. **Auth check:** Scripts exit cleanly when FAL_KEY not set
3. **search.sh:** `bash scripts/search.sh --query "flux" --limit 3` returns model list
4. **schema.sh:** `bash scripts/schema.sh --model "fal-ai/flux/dev" --input` returns input params
5. **pricing.sh:** `bash scripts/pricing.sh --model "fal-ai/flux/dev"` returns pricing
6. **run.sh:** `bash scripts/run.sh --model "fal-ai/flux/dev" --prompt "a red circle" --set num_images=1` returns image
7. **upload.sh:** `bash scripts/upload.sh --file ./test.jpg` returns CDN URL
8. **queue.sh:** Submit, check status, get result for a quick model
9. **docs.sh:** `bash scripts/docs.sh --query "lora"` returns doc links
10. **Hook:** `CLAUDE_PLUGIN_ROOT=. bash hooks/session-start` outputs valid JSON
11. **No Python references:** `grep -r 'uv run\|python\|pyproject\|fal_operator' skills/ hooks/ README.md` returns nothing
12. **SKILL.md loadable:** Both skills have valid frontmatter (name + description only)
