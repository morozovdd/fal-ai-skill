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
        (._model) as $model |
        (.prices // [])[] |
        "\($model)  $\(.unit_price // "N/A")/\(.unit // "call")  \(.currency // "USD")"
    '
fi
