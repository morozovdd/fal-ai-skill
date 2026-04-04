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
    count=$(echo "$result" | jq '(.models // .data // []) | length')
    if [ "$count" -eq 0 ]; then
        echo "No models found."
        exit 0
    fi

    echo "$result" | jq -r '
        (.models // .data // []) | to_entries[] |
        "\(.key + 1). \(.value.endpoint_id) [\(.value.metadata.category // .value.category // "unknown")] \(
            if .value.pricing then
                "$\(.value.pricing.price // "N/A")/\(.value.pricing.unit // "call")"
            else
                "pricing: N/A"
            end
        )"
    '
fi
