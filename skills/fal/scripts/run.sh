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
