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
