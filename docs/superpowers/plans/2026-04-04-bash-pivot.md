# Bash Pivot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Python operator engine with zero-dependency bash/curl scripts, making SKILL.md the workflow brain and scripts the API hands.

**Architecture:** Shared lib (common.sh) provides auth, HTTP, and jq helpers. Seven thin scripts handle fal.ai API calls. SKILL.md encodes the workflow intelligence (discover->probe->refine->final). Zero Python dependency.

**Tech Stack:** Bash, curl, jq

---

## Task 1: Delete Python engine and static references

Delete all Python infrastructure and static reference files that are being replaced by bash scripts and dynamic discovery.

- [ ] **Step 1.1** Delete `fal_operator/` directory (the Python engine)

```bash
rm -rf fal_operator/
```

- [ ] **Step 1.2** Delete `scripts/fal.py` (the Python CLI entry point)

```bash
rm -f scripts/fal.py
```

- [ ] **Step 1.3** Delete `tests/test_fal_operator.py` and `tests/` directory

```bash
rm -rf tests/
```

- [ ] **Step 1.4** Delete `pyproject.toml` and `uv.lock`

```bash
rm -f pyproject.toml uv.lock
```

- [ ] **Step 1.5** Delete `skills/fal-workflow/references/` directory (static model data)

```bash
rm -rf skills/fal-workflow/references/
```

- [ ] **Step 1.6** Delete `references/` directory (session contract, decision policy)

```bash
rm -rf references/
```

- [ ] **Step 1.7** Verify deletions

```bash
# All of these should return "not found" / empty
ls fal_operator/ 2>&1       # Should say: No such file or directory
ls scripts/fal.py 2>&1      # Should say: No such file or directory
ls tests/ 2>&1               # Should say: No such file or directory
ls pyproject.toml 2>&1       # Should say: No such file or directory
ls uv.lock 2>&1              # Should say: No such file or directory
ls skills/fal-workflow/references/ 2>&1  # Should say: No such file or directory
ls references/ 2>&1          # Should say: No such file or directory
```

- [ ] **Step 1.8** Commit

```bash
git add -A
git commit -m "chore: delete Python operator engine and static references

Remove fal_operator/, scripts/fal.py, tests/, pyproject.toml, uv.lock,
skills/fal-workflow/references/, and references/. These are replaced by
zero-dependency bash/curl scripts in the next commits."
```

---

## Task 2: Create shared library (`skills/fal/lib/common.sh`)

This is the foundation all 7 scripts depend on. Provides auth, HTTP helpers, jq parsing, and constants.

- [ ] **Step 2.1** Create directory structure

```bash
mkdir -p skills/fal/lib
mkdir -p skills/fal/scripts
```

- [ ] **Step 2.2** Create `skills/fal/lib/common.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# common.sh — shared auth, HTTP helpers, jq parsing, constants
# Sourced by all fal.ai scripts. Never executed directly.

set -euo pipefail

# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[1]}")" && pwd)"
LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$LIB_DIR/../../.." && pwd)"

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
FAL_API_BASE="https://api.fal.ai/v1"
FAL_RUN_BASE="https://fal.run"
FAL_QUEUE_BASE="https://queue.fal.run"
FAL_OPENAPI_BASE="https://fal.ai/api/openapi/queue/openapi.json"
FAL_DOCS_URL="https://fal.ai/docs/llms.txt"
FAL_STORAGE_TOKEN_URL="https://rest.alpha.fal.ai/storage/auth/token?storage_type=fal-cdn-v3"

# ---------------------------------------------------------------------------
# Flags (set by scripts before calling helpers)
# ---------------------------------------------------------------------------
FAL_RAW_JSON="${FAL_RAW_JSON:-}"

# ---------------------------------------------------------------------------
# Dependency check
# ---------------------------------------------------------------------------
fal_check_deps() {
    local missing=()
    if ! command -v curl &>/dev/null; then
        missing+=("curl")
    fi
    if ! command -v jq &>/dev/null; then
        missing+=("jq")
    fi
    if [ ${#missing[@]} -gt 0 ]; then
        echo "Error: missing required dependencies: ${missing[*]}" >&2
        echo "" >&2
        echo "Install them:" >&2
        if [[ "$(uname)" == "Darwin" ]]; then
            echo "  brew install ${missing[*]}" >&2
        elif command -v apt-get &>/dev/null; then
            echo "  sudo apt-get install ${missing[*]}" >&2
        elif command -v dnf &>/dev/null; then
            echo "  sudo dnf install ${missing[*]}" >&2
        else
            echo "  Please install: ${missing[*]}" >&2
        fi
        exit 1
    fi
}

# ---------------------------------------------------------------------------
# Environment loading
# ---------------------------------------------------------------------------
fal_load_env() {
    # Try .env in current directory, then project root
    local env_file=""
    if [ -f ".env" ]; then
        env_file=".env"
    elif [ -f "$PROJECT_ROOT/.env" ]; then
        env_file="$PROJECT_ROOT/.env"
    fi
    if [ -n "$env_file" ]; then
        # Source only KEY=VALUE lines, skip comments and empty lines
        while IFS= read -r line; do
            # Skip empty lines and comments
            [[ -z "$line" || "$line" == \#* ]] && continue
            # Only export if it looks like KEY=VALUE
            if [[ "$line" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; then
                export "$line"
            fi
        done < "$env_file"
    fi
}

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
fal_require_key() {
    fal_load_env
    if [ -z "${FAL_KEY:-}" ]; then
        echo "Error: FAL_KEY is not set." >&2
        echo "" >&2
        echo "Set it via environment variable or .env file:" >&2
        echo "  export FAL_KEY=your_key_here" >&2
        echo "" >&2
        echo "Get a key at: https://fal.ai/dashboard/keys" >&2
        exit 1
    fi
}

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------
# All HTTP helpers use the pattern:
#   response=$(curl -s -w '\n%{http_code}' ...)
#   body = all lines except last
#   status = last line
# On 4xx/5xx: extract error via jq, print to stderr, exit 1
# On success: echo body to stdout

fal_get() {
    local url="$1"
    local response
    response=$(curl -s -w '\n%{http_code}' \
        -H "Authorization: Key ${FAL_KEY}" \
        -H "Accept: application/json" \
        "$url")

    local body status
    status=$(echo "$response" | tail -n1)
    body=$(echo "$response" | sed '$d')

    if [ "$status" -ge 400 ] 2>/dev/null; then
        local err_msg
        err_msg=$(echo "$body" | jq -r '.detail // .message // .error // "Unknown error"' 2>/dev/null || echo "$body")
        echo "Error: HTTP $status — $err_msg" >&2
        exit 1
    fi

    echo "$body"
}

fal_post() {
    local url="$1"
    local payload="${2:-{\}}"
    local response
    response=$(curl -s -w '\n%{http_code}' \
        -X POST \
        -H "Authorization: Key ${FAL_KEY}" \
        -H "Content-Type: application/json" \
        -H "Accept: application/json" \
        -d "$payload" \
        "$url")

    local body status
    status=$(echo "$response" | tail -n1)
    body=$(echo "$response" | sed '$d')

    if [ "$status" -ge 400 ] 2>/dev/null; then
        local err_msg
        err_msg=$(echo "$body" | jq -r '.detail // .message // .error // "Unknown error"' 2>/dev/null || echo "$body")
        echo "Error: HTTP $status — $err_msg" >&2
        exit 1
    fi

    echo "$body"
}

fal_put() {
    local url="$1"
    local response
    response=$(curl -s -w '\n%{http_code}' \
        -X PUT \
        -H "Authorization: Key ${FAL_KEY}" \
        -H "Accept: application/json" \
        "$url")

    local body status
    status=$(echo "$response" | tail -n1)
    body=$(echo "$response" | sed '$d')

    if [ "$status" -ge 400 ] 2>/dev/null; then
        local err_msg
        err_msg=$(echo "$body" | jq -r '.detail // .message // .error // "Unknown error"' 2>/dev/null || echo "$body")
        echo "Error: HTTP $status — $err_msg" >&2
        exit 1
    fi

    echo "$body"
}

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
fal_output() {
    local json="$1"
    if [ -n "$FAL_RAW_JSON" ]; then
        echo "$json"
    else
        echo "$json" | jq .
    fi
}

# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------
fal_error() {
    echo "Error: $1" >&2
    exit 1
}
```

- [ ] **Step 2.3** Make common.sh executable (optional, since it's sourced not run)

```bash
chmod +x skills/fal/lib/common.sh
```

- [ ] **Step 2.4** Test

```bash
source skills/fal/lib/common.sh && echo "Loaded OK"
```

Expected output:
```
Loaded OK
```

- [ ] **Step 2.5** Commit

```bash
git add skills/fal/lib/common.sh
git commit -m "feat: add shared bash library (common.sh)

Provides auth, HTTP helpers (fal_get/fal_post/fal_put), jq output,
dependency checking, and API constants. Foundation for all 7 scripts."
```

---

## Task 3: Create `search.sh` — Model Discovery

- [ ] **Step 3.1** Create `skills/fal/scripts/search.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# search.sh — discover fal.ai models by query and category
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash search.sh [OPTIONS]

Discover fal.ai models by query and/or category.

Options:
  --query TEXT        Search query (e.g. "flux", "video generation")
  --category TEXT     Filter by category (e.g. "text-to-image", "image-to-video")
  --limit N           Max results (default: 10)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash search.sh --query "flux" --limit 5
  bash search.sh --category "text-to-image" --limit 3
  bash search.sh --query "video" --category "image-to-video" --json
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
QUERY=""
CATEGORY=""
LIMIT="10"

while [ $# -gt 0 ]; do
    case "$1" in
        --query)    QUERY="$2"; shift 2 ;;
        --category) CATEGORY="$2"; shift 2 ;;
        --limit)    LIMIT="$2"; shift 2 ;;
        --json)     FAL_RAW_JSON=1; shift ;;
        --help)     show_help ;;
        *)          fal_error "Unknown option: $1. Use --help for usage." ;;
    esac
done

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
fal_check_deps
fal_require_key

# Build query string
params="include_pricing=true&limit=${LIMIT}"
if [ -n "$QUERY" ]; then
    params="${params}&q=$(printf '%s' "$QUERY" | jq -sRr @uri)"
fi
if [ -n "$CATEGORY" ]; then
    params="${params}&category=$(printf '%s' "$CATEGORY" | jq -sRr @uri)"
fi

url="${FAL_API_BASE}/models?${params}"
result=$(fal_get "$url")

# Output
if [ -n "$FAL_RAW_JSON" ]; then
    fal_output "$result"
else
    # Parse and display human-readable list
    count=$(echo "$result" | jq '.data | length')
    if [ "$count" -eq 0 ]; then
        echo "No models found."
        exit 0
    fi

    echo "$result" | jq -r '
        .data | to_entries[] |
        "\(.key + 1). \(.value.endpoint_id) [\(.value.category // "unknown")] \(
            if .value.pricing then
                "$\(.value.pricing.price // "N/A")/\(.value.pricing.unit // "call")"
            else
                "pricing: N/A"
            end
        )"
    '
fi
```

- [ ] **Step 3.2** Make executable

```bash
chmod +x skills/fal/scripts/search.sh
```

- [ ] **Step 3.3** Test

```bash
bash skills/fal/scripts/search.sh --help
```

Expected output:
```
Usage: bash search.sh [OPTIONS]

Discover fal.ai models by query and/or category.

Options:
  --query TEXT        Search query (e.g. "flux", "video generation")
  --category TEXT     Filter by category (e.g. "text-to-image", "image-to-video")
  --limit N           Max results (default: 10)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash search.sh --query "flux" --limit 5
  bash search.sh --category "text-to-image" --limit 3
  bash search.sh --query "video" --category "image-to-video" --json
```

- [ ] **Step 3.4** Commit

```bash
git add skills/fal/scripts/search.sh
git commit -m "feat: add search.sh for model discovery

Searches fal.ai models by query and category with pricing info.
Supports --json for raw output and human-readable numbered list."
```

---

## Task 4: Create `schema.sh` — Model Schema Lookup

- [ ] **Step 4.1** Create `skills/fal/scripts/schema.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# schema.sh — fetch model input/output schema from fal.ai OpenAPI endpoint
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash schema.sh --model MODEL [OPTIONS]

Fetch the input/output schema for a fal.ai model.

Options:
  --model TEXT        Model endpoint ID (required, e.g. "fal-ai/flux/dev")
  --input             Show only the input schema
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash schema.sh --model "fal-ai/flux/dev"
  bash schema.sh --model "fal-ai/flux/dev" --input
  bash schema.sh --model "fal-ai/flux/dev" --json
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
MODEL=""
INPUT_ONLY=""

while [ $# -gt 0 ]; do
    case "$1" in
        --model)  MODEL="$2"; shift 2 ;;
        --input)  INPUT_ONLY=1; shift ;;
        --json)   FAL_RAW_JSON=1; shift ;;
        --help)   show_help ;;
        *)        fal_error "Unknown option: $1. Use --help for usage." ;;
    esac
done

if [ -z "$MODEL" ]; then
    fal_error "--model is required. Use --help for usage."
fi

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
fal_check_deps
fal_require_key

encoded_model=$(printf '%s' "$MODEL" | jq -sRr @uri)
url="${FAL_OPENAPI_BASE}?endpoint_id=${encoded_model}"
result=$(fal_get "$url")

if [ -n "$INPUT_ONLY" ]; then
    # Extract the input schema from the OpenAPI spec
    # The POST request body schema contains the input parameters
    input_schema=$(echo "$result" | jq '
        .paths
        | to_entries[0].value.post.requestBody.content["application/json"].schema
        // (to_entries[] | select(.key | test("post$"; "i")) | .value.post.requestBody.content["application/json"].schema)
        // empty
    ' 2>/dev/null)

    if [ -z "$input_schema" ] || [ "$input_schema" = "null" ]; then
        # Fallback: try to find Input schema in components
        input_schema=$(echo "$result" | jq '
            .components.schemas
            | to_entries[]
            | select(.key | test("Input$"))
            | .value
        ' 2>/dev/null)
    fi

    if [ -z "$input_schema" ] || [ "$input_schema" = "null" ]; then
        fal_error "Could not extract input schema for $MODEL"
    fi

    fal_output "$input_schema"
else
    fal_output "$result"
fi
```

- [ ] **Step 4.2** Make executable

```bash
chmod +x skills/fal/scripts/schema.sh
```

- [ ] **Step 4.3** Test

```bash
bash skills/fal/scripts/schema.sh --help
```

Expected output:
```
Usage: bash schema.sh --model MODEL [OPTIONS]

Fetch the input/output schema for a fal.ai model.

Options:
  --model TEXT        Model endpoint ID (required, e.g. "fal-ai/flux/dev")
  --input             Show only the input schema
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash schema.sh --model "fal-ai/flux/dev"
  bash schema.sh --model "fal-ai/flux/dev" --input
  bash schema.sh --model "fal-ai/flux/dev" --json
```

- [ ] **Step 4.4** Commit

```bash
git add skills/fal/scripts/schema.sh
git commit -m "feat: add schema.sh for model schema lookup

Fetches OpenAPI schema for any fal.ai model. Supports --input
to extract only the input schema, and --json for raw output."
```

---

## Task 5: Create `pricing.sh` — Pricing Lookup

- [ ] **Step 5.1** Create `skills/fal/scripts/pricing.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# pricing.sh — look up pricing for one or more fal.ai models
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash pricing.sh --model MODEL [--model MODEL2 ...] [OPTIONS]

Look up pricing for one or more fal.ai models.

Options:
  --model TEXT        Model endpoint ID (required, repeatable)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash pricing.sh --model "fal-ai/flux/dev"
  bash pricing.sh --model "fal-ai/flux/dev" --model "fal-ai/flux-pro"
  bash pricing.sh --model "fal-ai/flux/dev" --json
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
MODELS=()

while [ $# -gt 0 ]; do
    case "$1" in
        --model)  MODELS+=("$2"); shift 2 ;;
        --json)   FAL_RAW_JSON=1; shift ;;
        --help)   show_help ;;
        *)        fal_error "Unknown option: $1. Use --help for usage." ;;
    esac
done

if [ ${#MODELS[@]} -eq 0 ]; then
    fal_error "At least one --model is required. Use --help for usage."
fi

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
fal_check_deps
fal_require_key

# Collect all results
all_results="[]"

for model in "${MODELS[@]}"; do
    encoded_model=$(printf '%s' "$model" | jq -sRr @uri)
    url="${FAL_API_BASE}/models/pricing?endpoint_id=${encoded_model}"
    result=$(fal_get "$url")
    # Append model ID to the result for display
    tagged=$(echo "$result" | jq --arg m "$model" '. + {"_model": $m}')
    all_results=$(echo "$all_results" | jq --argjson item "$tagged" '. + [$item]')
done

if [ -n "$FAL_RAW_JSON" ]; then
    fal_output "$all_results"
else
    echo "$all_results" | jq -r '
        .[] |
        "\(._model)  $\(.price // "N/A")/\(.unit // "call")  base: $\(.base_price // "N/A")  \(.description // "")"
    '
fi
```

- [ ] **Step 5.2** Make executable

```bash
chmod +x skills/fal/scripts/pricing.sh
```

- [ ] **Step 5.3** Test

```bash
bash skills/fal/scripts/pricing.sh --help
```

Expected output:
```
Usage: bash pricing.sh --model MODEL [--model MODEL2 ...] [OPTIONS]

Look up pricing for one or more fal.ai models.

Options:
  --model TEXT        Model endpoint ID (required, repeatable)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash pricing.sh --model "fal-ai/flux/dev"
  bash pricing.sh --model "fal-ai/flux/dev" --model "fal-ai/flux-pro"
  bash pricing.sh --model "fal-ai/flux/dev" --json
```

- [ ] **Step 5.4** Commit

```bash
git add skills/fal/scripts/pricing.sh
git commit -m "feat: add pricing.sh for model pricing lookup

Fetches pricing for one or more fal.ai models. Supports repeatable
--model flag and --json for raw output."
```

---

## Task 6: Create `upload.sh` — File Upload

- [ ] **Step 6.1** Create `skills/fal/scripts/upload.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# upload.sh — upload a local file to fal.ai CDN (two-step auth)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash upload.sh --file PATH [OPTIONS]

Upload a local file to fal.ai CDN storage.

Two-step process:
  1. Get an upload token from fal.ai storage auth
  2. Upload the file using the token

Options:
  --file PATH         Path to the local file (required)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash upload.sh --file ./photo.jpg
  bash upload.sh --file ./video.mp4 --json
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Content type detection
# ---------------------------------------------------------------------------
detect_content_type() {
    local file="$1"
    local ext="${file##*.}"
    ext=$(echo "$ext" | tr '[:upper:]' '[:lower:]')
    case "$ext" in
        jpg|jpeg)  echo "image/jpeg" ;;
        png)       echo "image/png" ;;
        gif)       echo "image/gif" ;;
        webp)      echo "image/webp" ;;
        bmp)       echo "image/bmp" ;;
        svg)       echo "image/svg+xml" ;;
        mp4)       echo "video/mp4" ;;
        mov)       echo "video/quicktime" ;;
        avi)       echo "video/x-msvideo" ;;
        webm)      echo "video/webm" ;;
        mp3)       echo "audio/mpeg" ;;
        wav)       echo "audio/wav" ;;
        ogg)       echo "audio/ogg" ;;
        flac)      echo "audio/flac" ;;
        m4a)       echo "audio/mp4" ;;
        pdf)       echo "application/pdf" ;;
        *)         echo "application/octet-stream" ;;
    esac
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
FILE=""

while [ $# -gt 0 ]; do
    case "$1" in
        --file)   FILE="$2"; shift 2 ;;
        --json)   FAL_RAW_JSON=1; shift ;;
        --help)   show_help ;;
        *)        fal_error "Unknown option: $1. Use --help for usage." ;;
    esac
done

if [ -z "$FILE" ]; then
    fal_error "--file is required. Use --help for usage."
fi

if [ ! -f "$FILE" ]; then
    fal_error "File not found: $FILE"
fi

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
fal_check_deps
fal_require_key

content_type=$(detect_content_type "$FILE")
file_name=$(basename "$FILE")

# Step 1: Get upload token
token_response=$(fal_post "$FAL_STORAGE_TOKEN_URL" '{}')
upload_token=$(echo "$token_response" | jq -r '.token // empty')
base_upload_url=$(echo "$token_response" | jq -r '.base_url // .upload_url // empty')

if [ -z "$upload_token" ] || [ -z "$base_upload_url" ]; then
    fal_error "Failed to get upload token. Response: $token_response"
fi

# Step 2: Upload the file
upload_url="${base_upload_url}/files/upload"

upload_response=$(curl -s -w '\n%{http_code}' \
    -X POST \
    -H "Authorization: Bearer ${upload_token}" \
    -H "Content-Type: ${content_type}" \
    -H "X-File-Name: ${file_name}" \
    --data-binary "@${FILE}" \
    "$upload_url")

upload_status=$(echo "$upload_response" | tail -n1)
upload_body=$(echo "$upload_response" | sed '$d')

if [ "$upload_status" -ge 400 ] 2>/dev/null; then
    local err_msg
    err_msg=$(echo "$upload_body" | jq -r '.detail // .message // .error // "Unknown error"' 2>/dev/null || echo "$upload_body")
    fal_error "Upload failed: HTTP $upload_status — $err_msg"
fi

access_url=$(echo "$upload_body" | jq -r '.access_url // .url // empty')

if [ -z "$access_url" ]; then
    fal_error "Upload succeeded but no URL returned. Response: $upload_body"
fi

# Output
if [ -n "$FAL_RAW_JSON" ]; then
    jq -n --arg url "$access_url" --arg ct "$content_type" --arg fn "$file_name" \
        '{"url": $url, "content_type": $ct, "file_name": $fn}'
else
    echo "$access_url"
fi
```

- [ ] **Step 6.2** Make executable

```bash
chmod +x skills/fal/scripts/upload.sh
```

- [ ] **Step 6.3** Test

```bash
bash skills/fal/scripts/upload.sh --help
```

Expected output:
```
Usage: bash upload.sh --file PATH [OPTIONS]

Upload a local file to fal.ai CDN storage.

Two-step process:
  1. Get an upload token from fal.ai storage auth
  2. Upload the file using the token

Options:
  --file PATH         Path to the local file (required)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash upload.sh --file ./photo.jpg
  bash upload.sh --file ./video.mp4 --json
```

- [ ] **Step 6.4** Commit

```bash
git add skills/fal/scripts/upload.sh
git commit -m "feat: add upload.sh for file upload to fal.ai CDN

Two-step upload: get auth token, then upload file. Auto-detects
content type from extension. Supports --json for structured output."
```

---

## Task 7: Create `run.sh` — Synchronous Model Execution

- [ ] **Step 7.1** Create `skills/fal/scripts/run.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# run.sh — synchronous model execution on fal.ai (with auto-upload)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash run.sh --model MODEL [OPTIONS]

Run a fal.ai model synchronously with the given inputs.

Options:
  --model TEXT        Model endpoint ID (required)
  --prompt TEXT       Text prompt
  --image-url URL     Input image URL
  --audio-url URL     Input audio URL
  --video-url URL     Input video URL
  --file PATH         Local file to auto-upload (detects type, sets url field)
  --set KEY=VALUE     Set any input field (repeatable)
  --json              Output raw JSON response
  --help              Show this help message

Auto-upload: If --file is given, the file is uploaded via upload.sh and the
resulting URL is mapped to the appropriate input field based on content type:
  image/* -> image_url, audio/* -> audio_url, video/* -> video_url

Examples:
  bash run.sh --model "fal-ai/flux/dev" --prompt "a sunset over mountains"
  bash run.sh --model "fal-ai/flux/dev" --prompt "zoom in" --image-url "https://..."
  bash run.sh --model "fal-ai/flux/dev" --prompt "edit" --file ./photo.jpg
  bash run.sh --model "fal-ai/flux/dev" --set num_images=1 --set image_size=landscape_4_3
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
MODEL=""
PROMPT=""
IMAGE_URL=""
AUDIO_URL=""
VIDEO_URL=""
FILE=""
declare -a SET_PAIRS=()

while [ $# -gt 0 ]; do
    case "$1" in
        --model)      MODEL="$2"; shift 2 ;;
        --prompt)     PROMPT="$2"; shift 2 ;;
        --image-url)  IMAGE_URL="$2"; shift 2 ;;
        --audio-url)  AUDIO_URL="$2"; shift 2 ;;
        --video-url)  VIDEO_URL="$2"; shift 2 ;;
        --file)       FILE="$2"; shift 2 ;;
        --set)        SET_PAIRS+=("$2"); shift 2 ;;
        --json)       FAL_RAW_JSON=1; shift ;;
        --help)       show_help ;;
        *)            fal_error "Unknown option: $1. Use --help for usage." ;;
    esac
done

if [ -z "$MODEL" ]; then
    fal_error "--model is required. Use --help for usage."
fi

# ---------------------------------------------------------------------------
# Auto-upload
# ---------------------------------------------------------------------------
fal_check_deps
fal_require_key

if [ -n "$FILE" ]; then
    if [ ! -f "$FILE" ]; then
        fal_error "File not found: $FILE"
    fi
    echo "Uploading $FILE..." >&2
    uploaded_url=$("$SCRIPT_DIR/upload.sh" --file "$FILE")
    echo "Uploaded: $uploaded_url" >&2

    # Detect content type and set appropriate URL field
    ext="${FILE##*.}"
    ext=$(echo "$ext" | tr '[:upper:]' '[:lower:]')
    case "$ext" in
        jpg|jpeg|png|gif|webp|bmp|svg)
            if [ -z "$IMAGE_URL" ]; then
                IMAGE_URL="$uploaded_url"
            fi
            ;;
        mp4|mov|avi|webm)
            if [ -z "$VIDEO_URL" ]; then
                VIDEO_URL="$uploaded_url"
            fi
            ;;
        mp3|wav|ogg|flac|m4a)
            if [ -z "$AUDIO_URL" ]; then
                AUDIO_URL="$uploaded_url"
            fi
            ;;
        *)
            # Unknown type — set as image_url by default
            if [ -z "$IMAGE_URL" ]; then
                IMAGE_URL="$uploaded_url"
            fi
            ;;
    esac
fi

# ---------------------------------------------------------------------------
# Build JSON payload
# ---------------------------------------------------------------------------
payload="{}"

if [ -n "$PROMPT" ]; then
    payload=$(echo "$payload" | jq --arg v "$PROMPT" '. + {"prompt": $v}')
fi
if [ -n "$IMAGE_URL" ]; then
    payload=$(echo "$payload" | jq --arg v "$IMAGE_URL" '. + {"image_url": $v}')
fi
if [ -n "$AUDIO_URL" ]; then
    payload=$(echo "$payload" | jq --arg v "$AUDIO_URL" '. + {"audio_url": $v}')
fi
if [ -n "$VIDEO_URL" ]; then
    payload=$(echo "$payload" | jq --arg v "$VIDEO_URL" '. + {"video_url": $v}')
fi

# Process --set KEY=VALUE pairs
for pair in "${SET_PAIRS[@]+"${SET_PAIRS[@]}"}"; do
    key="${pair%%=*}"
    value="${pair#*=}"
    # Try to parse value as JSON (number, boolean, object, array)
    # If it fails, treat as string
    if echo "$value" | jq . &>/dev/null; then
        payload=$(echo "$payload" | jq --argjson v "$value" --arg k "$key" '. + {($k): $v}')
    else
        payload=$(echo "$payload" | jq --arg v "$value" --arg k "$key" '. + {($k): $v}')
    fi
done

# ---------------------------------------------------------------------------
# Execute
# ---------------------------------------------------------------------------
url="${FAL_RUN_BASE}/${MODEL}"
result=$(fal_post "$url" "$payload")

# Output
if [ -n "$FAL_RAW_JSON" ]; then
    fal_output "$result"
else
    # Try to extract common output patterns for human display
    images=$(echo "$result" | jq -r '.images // empty' 2>/dev/null)
    video=$(echo "$result" | jq -r '.video.url // empty' 2>/dev/null)
    audio=$(echo "$result" | jq -r '.audio.url // .audio_file.url // empty' 2>/dev/null)
    output_text=$(echo "$result" | jq -r '.output // empty' 2>/dev/null)

    if [ -n "$images" ] && [ "$images" != "null" ] && [ "$images" != "" ]; then
        echo "$result" | jq -r '
            .images[] |
            "![Generated Image](\(.url))\n\(.width // "?")x\(.height // "?") | \(.content_type // "")"
        '
    elif [ -n "$video" ] && [ "$video" != "null" ] && [ "$video" != "" ]; then
        echo "[View video]($video)"
        duration=$(echo "$result" | jq -r '.video.duration // empty' 2>/dev/null)
        if [ -n "$duration" ] && [ "$duration" != "null" ]; then
            echo "Duration: ${duration}s"
        fi
    elif [ -n "$audio" ] && [ "$audio" != "null" ] && [ "$audio" != "" ]; then
        echo "[Listen to audio]($audio)"
    elif [ -n "$output_text" ] && [ "$output_text" != "null" ] && [ "$output_text" != "" ]; then
        echo "$output_text"
    else
        # Fallback: pretty print full response
        fal_output "$result"
    fi

    echo "" >&2
    echo "Model: $MODEL" >&2
fi
```

- [ ] **Step 7.2** Make executable

```bash
chmod +x skills/fal/scripts/run.sh
```

- [ ] **Step 7.3** Test

```bash
bash skills/fal/scripts/run.sh --help
```

Expected output:
```
Usage: bash run.sh --model MODEL [OPTIONS]

Run a fal.ai model synchronously with the given inputs.

Options:
  --model TEXT        Model endpoint ID (required)
  --prompt TEXT       Text prompt
  --image-url URL     Input image URL
  --audio-url URL     Input audio URL
  --video-url URL     Input video URL
  --file PATH         Local file to auto-upload (detects type, sets url field)
  --set KEY=VALUE     Set any input field (repeatable)
  --json              Output raw JSON response
  --help              Show this help message

Auto-upload: If --file is given, the file is uploaded via upload.sh and the
resulting URL is mapped to the appropriate input field based on content type:
  image/* -> image_url, audio/* -> audio_url, video/* -> video_url

Examples:
  bash run.sh --model "fal-ai/flux/dev" --prompt "a sunset over mountains"
  bash run.sh --model "fal-ai/flux/dev" --prompt "zoom in" --image-url "https://..."
  bash run.sh --model "fal-ai/flux/dev" --prompt "edit" --file ./photo.jpg
  bash run.sh --model "fal-ai/flux/dev" --set num_images=1 --set image_size=landscape_4_3
```

- [ ] **Step 7.4** Commit

```bash
git add skills/fal/scripts/run.sh
git commit -m "feat: add run.sh for synchronous model execution

Runs fal.ai models synchronously with prompt, URLs, and custom fields.
Auto-uploads local files via upload.sh with content type detection.
Formats output for images, video, audio, and text results."
```

---

## Task 8: Create `queue.sh` — Async Job Lifecycle

- [ ] **Step 8.1** Create `skills/fal/scripts/queue.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# queue.sh — async job lifecycle: submit, status, result, cancel, wait
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash queue.sh SUBCOMMAND [OPTIONS]

Manage async fal.ai jobs (queue-based execution).

Subcommands:
  submit    Submit a job to the queue
  status    Check job status
  result    Get completed job result
  cancel    Cancel a queued job
  wait      Poll until job completes or timeout

Options (submit):
  --model TEXT        Model endpoint ID (required)
  --prompt TEXT       Text prompt
  --file PATH         Local file to auto-upload
  --set KEY=VALUE     Set any input field (repeatable)

Options (status / result / cancel):
  --model TEXT        Model endpoint ID (required)
  --request-id TEXT   Job request ID (required)

Options (wait):
  --model TEXT        Model endpoint ID (required)
  --request-id TEXT   Job request ID (required)
  --timeout N         Max seconds to wait (default: 600)
  --poll-interval N   Seconds between polls (default: 3)

Global options:
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash queue.sh submit --model "fal-ai/kling-video/v2.6/pro/text-to-video" --prompt "a sunset"
  bash queue.sh status --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123"
  bash queue.sh result --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123"
  bash queue.sh cancel --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123"
  bash queue.sh wait --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123" --timeout 300
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Subcommand: submit
# ---------------------------------------------------------------------------
do_submit() {
    local model="" prompt="" file=""
    local -a set_pairs=()

    while [ $# -gt 0 ]; do
        case "$1" in
            --model)   model="$2"; shift 2 ;;
            --prompt)  prompt="$2"; shift 2 ;;
            --file)    file="$2"; shift 2 ;;
            --set)     set_pairs+=("$2"); shift 2 ;;
            --json)    FAL_RAW_JSON=1; shift ;;
            --help)    show_help ;;
            *)         fal_error "Unknown option for submit: $1" ;;
        esac
    done

    if [ -z "$model" ]; then
        fal_error "submit requires --model. Use --help for usage."
    fi

    # Build payload
    local payload="{}"

    if [ -n "$prompt" ]; then
        payload=$(echo "$payload" | jq --arg v "$prompt" '. + {"prompt": $v}')
    fi

    # Auto-upload file
    if [ -n "$file" ]; then
        if [ ! -f "$file" ]; then
            fal_error "File not found: $file"
        fi
        echo "Uploading $file..." >&2
        local uploaded_url
        uploaded_url=$("$SCRIPT_DIR/upload.sh" --file "$file")
        echo "Uploaded: $uploaded_url" >&2

        local ext="${file##*.}"
        ext=$(echo "$ext" | tr '[:upper:]' '[:lower:]')
        case "$ext" in
            jpg|jpeg|png|gif|webp|bmp|svg)
                payload=$(echo "$payload" | jq --arg v "$uploaded_url" '. + {"image_url": $v}')
                ;;
            mp4|mov|avi|webm)
                payload=$(echo "$payload" | jq --arg v "$uploaded_url" '. + {"video_url": $v}')
                ;;
            mp3|wav|ogg|flac|m4a)
                payload=$(echo "$payload" | jq --arg v "$uploaded_url" '. + {"audio_url": $v}')
                ;;
            *)
                payload=$(echo "$payload" | jq --arg v "$uploaded_url" '. + {"image_url": $v}')
                ;;
        esac
    fi

    # Process --set KEY=VALUE pairs
    for pair in "${set_pairs[@]+"${set_pairs[@]}"}"; do
        local key="${pair%%=*}"
        local value="${pair#*=}"
        if echo "$value" | jq . &>/dev/null; then
            payload=$(echo "$payload" | jq --argjson v "$value" --arg k "$key" '. + {($k): $v}')
        else
            payload=$(echo "$payload" | jq --arg v "$value" --arg k "$key" '. + {($k): $v}')
        fi
    done

    local url="${FAL_QUEUE_BASE}/${model}"
    local result
    result=$(fal_post "$url" "$payload")

    if [ -n "$FAL_RAW_JSON" ]; then
        fal_output "$result"
    else
        local request_id
        request_id=$(echo "$result" | jq -r '.request_id // empty')
        if [ -n "$request_id" ]; then
            echo "Job submitted."
            echo "Request ID: $request_id"
            echo ""
            echo "Check status:"
            echo "  bash $SCRIPT_DIR/queue.sh status --model \"$model\" --request-id \"$request_id\""
            echo ""
            echo "Wait for result:"
            echo "  bash $SCRIPT_DIR/queue.sh wait --model \"$model\" --request-id \"$request_id\""
        else
            fal_output "$result"
        fi
    fi
}

# ---------------------------------------------------------------------------
# Subcommand: status
# ---------------------------------------------------------------------------
do_status() {
    local model="" request_id=""

    while [ $# -gt 0 ]; do
        case "$1" in
            --model)       model="$2"; shift 2 ;;
            --request-id)  request_id="$2"; shift 2 ;;
            --json)        FAL_RAW_JSON=1; shift ;;
            --help)        show_help ;;
            *)             fal_error "Unknown option for status: $1" ;;
        esac
    done

    if [ -z "$model" ] || [ -z "$request_id" ]; then
        fal_error "status requires --model and --request-id. Use --help for usage."
    fi

    local url="${FAL_QUEUE_BASE}/${model}/requests/${request_id}/status"
    local result
    result=$(fal_get "$url")

    if [ -n "$FAL_RAW_JSON" ]; then
        fal_output "$result"
    else
        local status
        status=$(echo "$result" | jq -r '.status // "UNKNOWN"')
        echo "Status: $status"

        local queue_position
        queue_position=$(echo "$result" | jq -r '.queue_position // empty' 2>/dev/null)
        if [ -n "$queue_position" ] && [ "$queue_position" != "null" ]; then
            echo "Queue position: $queue_position"
        fi

        local logs
        logs=$(echo "$result" | jq -r '.logs // empty' 2>/dev/null)
        if [ -n "$logs" ] && [ "$logs" != "null" ] && [ "$logs" != "[]" ]; then
            echo "Logs:"
            echo "$result" | jq -r '.logs[] | "  [\(.timestamp // "")] \(.message // "")"' 2>/dev/null
        fi
    fi
}

# ---------------------------------------------------------------------------
# Subcommand: result
# ---------------------------------------------------------------------------
do_result() {
    local model="" request_id=""

    while [ $# -gt 0 ]; do
        case "$1" in
            --model)       model="$2"; shift 2 ;;
            --request-id)  request_id="$2"; shift 2 ;;
            --json)        FAL_RAW_JSON=1; shift ;;
            --help)        show_help ;;
            *)             fal_error "Unknown option for result: $1" ;;
        esac
    done

    if [ -z "$model" ] || [ -z "$request_id" ]; then
        fal_error "result requires --model and --request-id. Use --help for usage."
    fi

    local url="${FAL_QUEUE_BASE}/${model}/requests/${request_id}"
    local result
    result=$(fal_get "$url")
    fal_output "$result"
}

# ---------------------------------------------------------------------------
# Subcommand: cancel
# ---------------------------------------------------------------------------
do_cancel() {
    local model="" request_id=""

    while [ $# -gt 0 ]; do
        case "$1" in
            --model)       model="$2"; shift 2 ;;
            --request-id)  request_id="$2"; shift 2 ;;
            --json)        FAL_RAW_JSON=1; shift ;;
            --help)        show_help ;;
            *)             fal_error "Unknown option for cancel: $1" ;;
        esac
    done

    if [ -z "$model" ] || [ -z "$request_id" ]; then
        fal_error "cancel requires --model and --request-id. Use --help for usage."
    fi

    local url="${FAL_QUEUE_BASE}/${model}/requests/${request_id}/cancel"
    local result
    result=$(fal_put "$url")

    if [ -n "$FAL_RAW_JSON" ]; then
        fal_output "$result"
    else
        echo "Job $request_id cancelled."
    fi
}

# ---------------------------------------------------------------------------
# Subcommand: wait
# ---------------------------------------------------------------------------
do_wait() {
    local model="" request_id="" timeout=600 poll_interval=3

    while [ $# -gt 0 ]; do
        case "$1" in
            --model)          model="$2"; shift 2 ;;
            --request-id)     request_id="$2"; shift 2 ;;
            --timeout)        timeout="$2"; shift 2 ;;
            --poll-interval)  poll_interval="$2"; shift 2 ;;
            --json)           FAL_RAW_JSON=1; shift ;;
            --help)           show_help ;;
            *)                fal_error "Unknown option for wait: $1" ;;
        esac
    done

    if [ -z "$model" ] || [ -z "$request_id" ]; then
        fal_error "wait requires --model and --request-id. Use --help for usage."
    fi

    local elapsed=0
    local status_url="${FAL_QUEUE_BASE}/${model}/requests/${request_id}/status"

    echo "Waiting for job $request_id (timeout: ${timeout}s, poll: ${poll_interval}s)..." >&2

    while [ "$elapsed" -lt "$timeout" ]; do
        local status_result
        status_result=$(fal_get "$status_url")
        local status
        status=$(echo "$status_result" | jq -r '.status // "UNKNOWN"')

        case "$status" in
            COMPLETED)
                echo "Job completed after ${elapsed}s." >&2
                # Fetch and return the full result
                local result_url="${FAL_QUEUE_BASE}/${model}/requests/${request_id}"
                local result
                result=$(fal_get "$result_url")
                fal_output "$result"
                return 0
                ;;
            FAILED)
                echo "Job failed after ${elapsed}s." >&2
                fal_output "$status_result"
                exit 1
                ;;
            IN_QUEUE|IN_PROGRESS)
                local queue_pos
                queue_pos=$(echo "$status_result" | jq -r '.queue_position // empty' 2>/dev/null)
                if [ -n "$queue_pos" ] && [ "$queue_pos" != "null" ]; then
                    echo "  [${elapsed}s] $status (queue position: $queue_pos)" >&2
                else
                    echo "  [${elapsed}s] $status" >&2
                fi
                ;;
            *)
                echo "  [${elapsed}s] $status" >&2
                ;;
        esac

        sleep "$poll_interval"
        elapsed=$((elapsed + poll_interval))
    done

    fal_error "Timeout after ${timeout}s. Job $request_id status: use 'status' subcommand to check."
}

# ---------------------------------------------------------------------------
# Main dispatch
# ---------------------------------------------------------------------------
fal_check_deps
fal_require_key

if [ $# -eq 0 ]; then
    show_help
fi

SUBCOMMAND="$1"
shift

case "$SUBCOMMAND" in
    submit)  do_submit "$@" ;;
    status)  do_status "$@" ;;
    result)  do_result "$@" ;;
    cancel)  do_cancel "$@" ;;
    wait)    do_wait "$@" ;;
    --help)  show_help ;;
    *)       fal_error "Unknown subcommand: $SUBCOMMAND. Use --help for usage." ;;
esac
```

- [ ] **Step 8.2** Make executable

```bash
chmod +x skills/fal/scripts/queue.sh
```

- [ ] **Step 8.3** Test

```bash
bash skills/fal/scripts/queue.sh --help
```

Expected output:
```
Usage: bash queue.sh SUBCOMMAND [OPTIONS]

Manage async fal.ai jobs (queue-based execution).

Subcommands:
  submit    Submit a job to the queue
  status    Check job status
  result    Get completed job result
  cancel    Cancel a queued job
  wait      Poll until job completes or timeout

Options (submit):
  --model TEXT        Model endpoint ID (required)
  --prompt TEXT       Text prompt
  --file PATH         Local file to auto-upload
  --set KEY=VALUE     Set any input field (repeatable)

Options (status / result / cancel):
  --model TEXT        Model endpoint ID (required)
  --request-id TEXT   Job request ID (required)

Options (wait):
  --model TEXT        Model endpoint ID (required)
  --request-id TEXT   Job request ID (required)
  --timeout N         Max seconds to wait (default: 600)
  --poll-interval N   Seconds between polls (default: 3)

Global options:
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash queue.sh submit --model "fal-ai/kling-video/v2.6/pro/text-to-video" --prompt "a sunset"
  bash queue.sh status --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123"
  bash queue.sh result --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123"
  bash queue.sh cancel --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123"
  bash queue.sh wait --model "fal-ai/kling-video/v2.6/pro/text-to-video" --request-id "abc123" --timeout 300
```

- [ ] **Step 8.4** Commit

```bash
git add skills/fal/scripts/queue.sh
git commit -m "feat: add queue.sh for async job lifecycle

Supports submit, status, result, cancel, and wait subcommands.
Wait polls with configurable timeout and interval. Auto-uploads
files on submit."
```

---

## Task 9: Create `docs.sh` — Documentation Search

- [ ] **Step 9.1** Create `skills/fal/scripts/docs.sh` with the following exact content:

```bash
#!/usr/bin/env bash
# docs.sh — search fal.ai documentation via llms.txt
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../lib/common.sh"

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
show_help() {
    cat <<'HELP'
Usage: bash docs.sh --query TEXT [OPTIONS]

Search fal.ai documentation by keyword.

Fetches the fal.ai docs index and filters entries matching your query
(case-insensitive match against title and URL).

Options:
  --query TEXT        Search terms (required)
  --limit N           Max results (default: 10)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash docs.sh --query "flux lora training"
  bash docs.sh --query "image-to-video" --limit 5
  bash docs.sh --query "api reference" --json
HELP
    exit 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
QUERY=""
LIMIT=10

while [ $# -gt 0 ]; do
    case "$1" in
        --query)  QUERY="$2"; shift 2 ;;
        --limit)  LIMIT="$2"; shift 2 ;;
        --json)   FAL_RAW_JSON=1; shift ;;
        --help)   show_help ;;
        *)        fal_error "Unknown option: $1. Use --help for usage." ;;
    esac
done

if [ -z "$QUERY" ]; then
    fal_error "--query is required. Use --help for usage."
fi

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
fal_check_deps

# Fetch the docs index (no auth required)
docs_content=$(curl -s "$FAL_DOCS_URL")

if [ -z "$docs_content" ]; then
    fal_error "Failed to fetch documentation index from $FAL_DOCS_URL"
fi

# Split query into individual terms for matching
IFS=' ' read -ra query_terms <<< "$QUERY"

# Filter lines matching the markdown link pattern: - [Title](URL)
# Match all query terms (case-insensitive AND match)
matches=""
match_count=0

while IFS= read -r line; do
    # Only process lines that look like markdown links
    if [[ "$line" =~ ^[[:space:]]*-[[:space:]]*\[.*\]\(.*\) ]]; then
        line_lower=$(echo "$line" | tr '[:upper:]' '[:lower:]')
        all_match=true
        for term in "${query_terms[@]}"; do
            term_lower=$(echo "$term" | tr '[:upper:]' '[:lower:]')
            if [[ "$line_lower" != *"$term_lower"* ]]; then
                all_match=false
                break
            fi
        done
        if $all_match; then
            matches="${matches}${line}"$'\n'
            match_count=$((match_count + 1))
            if [ "$match_count" -ge "$LIMIT" ]; then
                break
            fi
        fi
    fi
done <<< "$docs_content"

# Remove trailing newline
matches=$(echo -n "$matches" | sed '/^$/d')

if [ -z "$matches" ]; then
    if [ -n "$FAL_RAW_JSON" ]; then
        echo '{"results": [], "query": "'"$QUERY"'", "count": 0}'
    else
        echo "No documentation found for: $QUERY"
    fi
    exit 0
fi

if [ -n "$FAL_RAW_JSON" ]; then
    # Parse markdown links into JSON array
    json_results="[]"
    while IFS= read -r line; do
        [ -z "$line" ] && continue
        # Extract title and URL from: - [Title](URL) or similar
        title=$(echo "$line" | sed -n 's/.*\[\(.*\)\].*/\1/p')
        url=$(echo "$line" | sed -n 's/.*(\(.*\)).*/\1/p')
        if [ -n "$title" ] && [ -n "$url" ]; then
            json_results=$(echo "$json_results" | jq \
                --arg t "$title" --arg u "$url" \
                '. + [{"title": $t, "url": $u}]')
        fi
    done <<< "$matches"
    echo "$json_results" | jq --arg q "$QUERY" --arg c "$match_count" \
        '{"results": ., "query": $q, "count": ($c | tonumber)}'
else
    echo "Documentation results for: $QUERY"
    echo "---"
    count=1
    while IFS= read -r line; do
        [ -z "$line" ] && continue
        title=$(echo "$line" | sed -n 's/.*\[\(.*\)\].*/\1/p')
        url=$(echo "$line" | sed -n 's/.*(\(.*\)).*/\1/p')
        if [ -n "$title" ] && [ -n "$url" ]; then
            echo "${count}. ${title}"
            echo "   ${url}"
            count=$((count + 1))
        fi
    done <<< "$matches"
fi
```

- [ ] **Step 9.2** Make executable

```bash
chmod +x skills/fal/scripts/docs.sh
```

- [ ] **Step 9.3** Test

```bash
bash skills/fal/scripts/docs.sh --help
```

Expected output:
```
Usage: bash docs.sh --query TEXT [OPTIONS]

Search fal.ai documentation by keyword.

Fetches the fal.ai docs index and filters entries matching your query
(case-insensitive match against title and URL).

Options:
  --query TEXT        Search terms (required)
  --limit N           Max results (default: 10)
  --json              Output raw JSON response
  --help              Show this help message

Examples:
  bash docs.sh --query "flux lora training"
  bash docs.sh --query "image-to-video" --limit 5
  bash docs.sh --query "api reference" --json
```

- [ ] **Step 9.4** Commit

```bash
git add skills/fal/scripts/docs.sh
git commit -m "feat: add docs.sh for documentation search

Fetches fal.ai docs index and filters by keyword. Matches all query
terms (AND logic) against titles and URLs. Supports --json output."
```

---

## Task 10: Rewrite `skills/fal/SKILL.md`

Full rewrite. SKILL.md becomes the workflow brain — it encodes the intelligence that guides the agent through discover->probe->refine->final using bash scripts.

- [ ] **Step 10.1** Overwrite `skills/fal/SKILL.md` with the following exact content:

```markdown
---
name: fal
description: Use for any fal.ai task — image/video/audio/3D generation, editing, analysis, model discovery, pricing, training. Triggers on "generate", "create", "edit", "upscale", "restore", "transcribe", "train", "fal pricing", "fal models", or any media AI task.
---

<SUBAGENT-STOP>
If you were dispatched as a subagent to execute a specific task, skip this skill.
</SUBAGENT-STOP>

# fal Skill

Intent-first workflow for fal.ai: discover models, probe cheaply, refine from feedback, execute with cost awareness. All API calls go through bash scripts — you provide the workflow intelligence.

## Prerequisites

- **bash** (any modern version)
- **curl** (HTTP client)
- **jq** (JSON processor)
- **FAL_KEY** environment variable (get one at https://fal.ai/dashboard/keys)

## Workflow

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

## Script Reference

All scripts live in `skills/fal/scripts/`. Run with `bash skills/fal/scripts/<name>.sh`.

| Script | Purpose | Key Flags |
|--------|---------|-----------|
| `search.sh` | Discover models | `--query`, `--category`, `--limit` |
| `schema.sh` | Model input/output schema | `--model`, `--input` |
| `pricing.sh` | Price lookup | `--model` (repeatable) |
| `run.sh` | Sync execution | `--model`, `--prompt`, `--file`, `--set K=V` |
| `queue.sh` | Async jobs | subcommands: `submit`, `status`, `result`, `cancel`, `wait` |
| `upload.sh` | File upload to CDN | `--file` |
| `docs.sh` | Documentation search | `--query`, `--limit` |

All scripts support `--json` for raw JSON output and `--help` for usage.

---

## WORKFLOW INSTRUCTIONS

These rules encode the workflow intelligence. Follow them for every fal.ai task.

### Step 1: Classify the Task

Identify the user's intent and map it to a model category.

| User intent contains | Category | Search flags |
|---------------------|----------|-------------|
| "generate image", "photo", "illustration", "draw" | text-to-image | `--category text-to-image` |
| "video from image", file + "animate", "bring to life" | image-to-video | `--category image-to-video` |
| "generate video", "clip", "video of" | text-to-video | `--category text-to-video` |
| "edit image", "style transfer", "remove bg", "upscale" | image-to-image | `--category image-to-image` |
| "speech", "voice", "read aloud", "TTS" | text-to-speech | `--category text-to-speech` |
| "transcribe", "speech to text", "STT" | speech-to-text | `--category speech-to-text` |
| "music", "audio generation", "sound" | text-to-music | `--category text-to-music` |
| "3D model", "mesh", "point cloud" | text-to-3d | `--category text-to-3d` |
| "train", "fine-tune", "lora" | training | `--query "training lora"` |

### Step 2: Discover Models

**Always discover first.** Never assume model IDs — they change.

```bash
bash skills/fal/scripts/search.sh --query "flux" --category "text-to-image" --limit 5
```

If the user specifies a model explicitly (e.g., "use flux dev"), skip discovery:
```bash
bash skills/fal/scripts/schema.sh --model "fal-ai/flux/dev" --input
```

### Step 3: Compare Pricing

Before executing, check costs:

```bash
bash skills/fal/scripts/pricing.sh --model "fal-ai/flux/dev" --model "fal-ai/flux-pro"
```

**Cost gate:** If pricing shows > $0.10/image or > $0.50/second of video, ask the user to confirm before running.

### Step 4: Probe (Cheap Sample)

Run a low-cost sample to validate the approach before committing to expensive generation.

**Probe reduction rules — always apply these for probes:**
- Set `num_images=1` (never generate multiple images in a probe)
- Set `duration` to minimum (e.g., 3s for video)
- Set `resolution` to minimum (e.g., 720p, or `square` image size)
- Halve `num_inference_steps` if the parameter exists
- Use `--set` to apply reductions:

```bash
bash skills/fal/scripts/run.sh --model "fal-ai/flux/dev" \
    --prompt "a sunset over mountains" \
    --set num_images=1 --set image_size=square
```

### Step 5: Review and Refine

Present the probe result to the user. If they request changes:
- Adjust parameters based on feedback (prompt, settings)
- Re-probe with the adjustments
- Do NOT re-discover unless the user asks to try a different model

### Step 6: Final Execution

Run with full quality settings:

```bash
bash skills/fal/scripts/run.sh --model "fal-ai/flux/dev" \
    --prompt "a sunset over mountains, cinematic lighting" \
    --set num_images=4 --set image_size=landscape_16_9
```

### Async Detection

Use `queue.sh` instead of `run.sh` for:
- Video generation (typically takes 30s-5min)
- Training/fine-tuning jobs
- Any task where the model's typical execution time exceeds ~30 seconds

```bash
# Submit async job
bash skills/fal/scripts/queue.sh submit --model "fal-ai/kling-video/v2.6/pro/text-to-video" \
    --prompt "cinematic sunset timelapse" --set duration=5

# Wait for completion (with timeout)
bash skills/fal/scripts/queue.sh wait --model "fal-ai/kling-video/v2.6/pro/text-to-video" \
    --request-id "REQUEST_ID" --timeout 300
```

---

## Common Patterns

### Generate an image
```bash
bash skills/fal/scripts/search.sh --query "flux" --category "text-to-image" --limit 3
bash skills/fal/scripts/run.sh --model "fal-ai/flux/dev" --prompt "a serene mountain landscape at sunset"
```

### Image-to-video (with file upload)
```bash
bash skills/fal/scripts/search.sh --category "image-to-video" --limit 3
bash skills/fal/scripts/queue.sh submit --model "fal-ai/kling-video/v2.6/pro/image-to-video" \
    --file ./photo.jpg --prompt "slow cinematic zoom"
```

### Text-to-speech
```bash
bash skills/fal/scripts/search.sh --query "speech" --category "text-to-speech" --limit 3
bash skills/fal/scripts/run.sh --model "fal-ai/f5-tts" --prompt "Hello world, this is a test."
```

### Transcribe audio
```bash
bash skills/fal/scripts/run.sh --model "fal-ai/whisper" --file ./recording.mp3
```

### Compare pricing before deciding
```bash
bash skills/fal/scripts/pricing.sh --model "fal-ai/flux/dev" --model "fal-ai/flux-pro" --model "fal-ai/flux/schnell"
```

### Check model schema to find exact parameters
```bash
bash skills/fal/scripts/schema.sh --model "fal-ai/flux/dev" --input
```

### Search documentation
```bash
bash skills/fal/scripts/docs.sh --query "flux lora training"
```

### Upload a file manually
```bash
bash skills/fal/scripts/upload.sh --file ./photo.jpg
# Returns: https://v3.fal.media/files/.../photo.jpg
```

---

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

**Audio:** Display as clickable links.
```
[Listen to audio](https://v3.fal.media/files/.../audio.mp3)
Model: fal-ai/f5-tts
```

**Async jobs:** Display request ID and follow-up commands.
```
Job submitted.
Request ID: abc123-def456
Check: bash skills/fal/scripts/queue.sh status --model "..." --request-id "abc123-def456"
Wait:  bash skills/fal/scripts/queue.sh wait --model "..." --request-id "abc123-def456"
```

---

## Multi-Model Pipelines

For chaining multiple models into a workflow (e.g., generate image -> animate -> add audio), use the `fal-ai:fal-workflow` skill instead. It handles structured JSON pipeline authoring with validation rules.
```

- [ ] **Step 10.2** Verify the file is valid

```bash
# Check frontmatter exists and has name + description
head -4 skills/fal/SKILL.md
# Should show:
# ---
# name: fal
# description: Use for any fal.ai task...
# ---
```

- [ ] **Step 10.3** Commit

```bash
git add skills/fal/SKILL.md
git commit -m "feat: rewrite fal SKILL.md as workflow brain

Replace Python CLI references with bash scripts. Add workflow
instructions: task classification, probe reduction, cost gates,
async detection, and refinement loop. SKILL.md now encodes the
intelligence, scripts are the API hands."
```

---

## Task 11: Update `skills/fal-workflow/SKILL.md`

Remove references to deleted files and replace Python CLI commands with bash script equivalents.

- [ ] **Step 11.1** Edit `skills/fal-workflow/SKILL.md` — remove the references block (lines 15-21)

Replace:
```markdown
**References:**
- [Model Reference](references/MODELS.md) - Detailed model configurations
- [Common Patterns](references/PATTERNS.md) - Reusable workflow patterns
- [Code Examples](references/EXAMPLES.md) - Code snippets and partial examples

**Troubleshooting Reference:**
- [Complete Workflows](references/WORKFLOWS.md) - Working JSON examples for debugging (use ONLY when user reports errors)
```

With:
```markdown
**Model Discovery:** Use `bash skills/fal/scripts/search.sh` and `bash skills/fal/scripts/schema.sh` to discover current models and their parameters dynamically. Do not hardcode model IDs.
```

- [ ] **Step 11.2** Edit `skills/fal-workflow/SKILL.md` — replace the Quick Reference Card's discovery commands (line 192)

Replace:
```markdown
Use `uv run python scripts/fal.py discover --query "model name"` to discover current models, or `uv run python scripts/fal.py schema --model "fal-ai/model-id"` for exact parameters. See `references/MODELS.md` for workflow code templates.
```

With:
```markdown
Use `bash skills/fal/scripts/search.sh --query "model name"` to discover current models, or `bash skills/fal/scripts/schema.sh --model "fal-ai/model-id"` for exact parameters.
```

- [ ] **Step 11.3** Edit `skills/fal-workflow/SKILL.md` — update the text-concat reference (line 114)

Replace:
```markdown
**To combine values:** Use `fal-ai/text-concat` or `fal-ai/workflow-utilities/merge-text`. See [Model Reference](references/MODELS.md#text-utilities-critical-for-combining-values).
```

With:
```markdown
**To combine values:** Use `fal-ai/text-concat` or `fal-ai/workflow-utilities/merge-text`. Use `bash skills/fal/scripts/schema.sh --model "fal-ai/text-concat" --input` to see exact parameters.
```

- [ ] **Step 11.4** Verify no references to deleted files remain

```bash
grep -n "references/" skills/fal-workflow/SKILL.md
grep -n "uv run" skills/fal-workflow/SKILL.md
grep -n "fal.py" skills/fal-workflow/SKILL.md
# All three should return nothing
```

- [ ] **Step 11.5** Commit

```bash
git add skills/fal-workflow/SKILL.md
git commit -m "fix: update fal-workflow SKILL.md for bash pivot

Remove references to deleted references/ directory files. Replace
Python CLI commands with bash script equivalents."
```

---

## Task 12: Update README, configs, and hook

### README.md

- [ ] **Step 12.1** Overwrite `README.md` with the following exact content:

```markdown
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
```

### .codex/INSTALL.md

- [ ] **Step 12.2** Overwrite `.codex/INSTALL.md` with the following exact content:

```markdown
# fal.ai Skills — Codex Setup

This plugin provides fal.ai skills for model discovery, execution, and multi-model pipeline authoring.

## Prerequisites

- bash
- curl
- jq
- `FAL_KEY` environment variable

## Usage

Read `skills/fal/SKILL.md` for the full workflow guide. Quick test:

```bash
bash skills/fal/scripts/search.sh --query "flux" --limit 3
```

For multi-model pipeline workflows, read `skills/fal-workflow/SKILL.md`.
```

### GEMINI.md

- [ ] **Step 12.3** Overwrite `GEMINI.md` with the following exact content:

```markdown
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
```

### hooks/session-start

- [ ] **Step 12.4** Overwrite `hooks/session-start` with the following exact content:

```bash
#!/usr/bin/env bash
set -euo pipefail

CONTEXT="fal.ai skills available. Use the 'fal' skill for image/video/audio/3D generation, editing, analysis, model discovery, pricing, and training. Use 'fal-workflow' for multi-model JSON pipeline authoring. Requires: bash, curl, jq, FAL_KEY."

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

- [ ] **Step 12.5** Verify all configs

```bash
# Hook produces valid JSON
CLAUDE_PLUGIN_ROOT=. bash hooks/session-start | jq .
# Expected: {"hookSpecificOutput":{"additionalContext":"fal.ai skills available..."}}

# No Python references in updated files
grep -l "python\|uv run\|pyproject\|fal_operator\|Python 3" README.md .codex/INSTALL.md GEMINI.md hooks/session-start
# Expected: no output (no matches)
```

- [ ] **Step 12.6** Commit

```bash
git add README.md .codex/INSTALL.md GEMINI.md hooks/session-start
git commit -m "docs: update README, configs, hook for bash pivot

Remove all Python/uv references. Document bash/curl/jq prerequisites.
Update project layout and quick start examples."
```

---

## Task 13: Final Verification

Comprehensive checks to ensure the pivot is complete and consistent.

- [ ] **Step 13.1** Verify directory structure

```bash
ls -la skills/fal/lib/common.sh
ls -la skills/fal/scripts/search.sh
ls -la skills/fal/scripts/schema.sh
ls -la skills/fal/scripts/pricing.sh
ls -la skills/fal/scripts/run.sh
ls -la skills/fal/scripts/queue.sh
ls -la skills/fal/scripts/upload.sh
ls -la skills/fal/scripts/docs.sh
```

All 8 files should exist and be executable.

- [ ] **Step 13.2** Verify no Python remnants

```bash
# Check for any Python files (should only find .venv/ or __pycache__ which are gitignored)
find . -name "*.py" -not -path "./.venv/*" -not -path "./__pycache__/*" -not -path "./.pytest_cache/*"
# Expected: no output

# Check for Python references in tracked files
grep -r "uv run\|python scripts\|pyproject\|fal_operator\|import fal" skills/ hooks/ README.md GEMINI.md .codex/ --include="*.md" --include="*.sh" --include="*.json"
# Expected: no output
```

- [ ] **Step 13.3** Verify all scripts have --help

```bash
bash skills/fal/scripts/search.sh --help > /dev/null 2>&1 && echo "search.sh: OK"
bash skills/fal/scripts/schema.sh --help > /dev/null 2>&1 && echo "schema.sh: OK"
bash skills/fal/scripts/pricing.sh --help > /dev/null 2>&1 && echo "pricing.sh: OK"
bash skills/fal/scripts/run.sh --help > /dev/null 2>&1 && echo "run.sh: OK"
bash skills/fal/scripts/queue.sh --help > /dev/null 2>&1 && echo "queue.sh: OK"
bash skills/fal/scripts/upload.sh --help > /dev/null 2>&1 && echo "upload.sh: OK"
bash skills/fal/scripts/docs.sh --help > /dev/null 2>&1 && echo "docs.sh: OK"
```

Expected output:
```
search.sh: OK
schema.sh: OK
pricing.sh: OK
run.sh: OK
queue.sh: OK
upload.sh: OK
docs.sh: OK
```

- [ ] **Step 13.4** Verify common.sh loads cleanly

```bash
source skills/fal/lib/common.sh && echo "common.sh: OK"
```

Expected output:
```
common.sh: OK
```

- [ ] **Step 13.5** Verify hook produces valid JSON

```bash
CLAUDE_PLUGIN_ROOT=. bash hooks/session-start | jq -e . > /dev/null && echo "hook: OK"
```

Expected output:
```
hook: OK
```

- [ ] **Step 13.6** Verify SKILL.md frontmatter

```bash
head -4 skills/fal/SKILL.md
# Should show:
# ---
# name: fal
# description: Use for any fal.ai task...
# ---

head -4 skills/fal-workflow/SKILL.md
# Should show:
# ---
# name: fal-workflow
# description: Use when creating fal.ai multi-model pipeline...
# ---
```

- [ ] **Step 13.7** Verify deleted files are gone

```bash
test ! -d fal_operator && echo "fal_operator/: deleted OK"
test ! -f scripts/fal.py && echo "scripts/fal.py: deleted OK"
test ! -d tests && echo "tests/: deleted OK"
test ! -f pyproject.toml && echo "pyproject.toml: deleted OK"
test ! -f uv.lock && echo "uv.lock: deleted OK"
test ! -d skills/fal-workflow/references && echo "fal-workflow/references/: deleted OK"
test ! -d references && echo "references/: deleted OK"
```

Expected output:
```
fal_operator/: deleted OK
scripts/fal.py: deleted OK
tests/: deleted OK
pyproject.toml: deleted OK
uv.lock: deleted OK
fal-workflow/references/: deleted OK
references/: deleted OK
```

- [ ] **Step 13.8** Run a live smoke test (requires FAL_KEY)

```bash
# This step requires a valid FAL_KEY. Skip if not available.
bash skills/fal/scripts/search.sh --query "flux" --limit 3
# Expected: numbered list of flux models with pricing

bash skills/fal/scripts/schema.sh --model "fal-ai/flux/dev" --input --json | jq 'keys'
# Expected: list of schema property keys

bash skills/fal/scripts/pricing.sh --model "fal-ai/flux/dev"
# Expected: pricing line for flux/dev

bash skills/fal/scripts/docs.sh --query "image" --limit 3
# Expected: numbered documentation results
```

- [ ] **Step 13.9** Final commit (if any fixups were needed)

```bash
# Only if previous steps required fixes
git add -A
git commit -m "fix: final verification fixups for bash pivot"
```
