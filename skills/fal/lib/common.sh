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
            # Strip CRLF
            line="${line%$'\r'}"
            # Skip empty lines and comments
            [[ -z "$line" || "$line" == \#* ]] && continue
            # Only export if it looks like KEY=VALUE
            if [[ "$line" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; then
                # Strip surrounding quotes from value
                local key="${line%%=*}"
                local val="${line#*=}"
                val="${val#\"}" && val="${val%\"}"
                val="${val#\'}" && val="${val%\'}"
                export "${key}=${val}"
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
