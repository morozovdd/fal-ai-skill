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
