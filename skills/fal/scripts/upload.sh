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
