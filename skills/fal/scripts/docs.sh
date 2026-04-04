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
