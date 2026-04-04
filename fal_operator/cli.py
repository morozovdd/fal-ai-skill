from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .api import FalAPI, FalAPIError
from .policy import (
    TaskProfile,
    choose_probe_candidate,
    classify_task,
    extract_pricing,
    is_async_task,
    rank_candidates,
    should_confirm_expensive_run,
)
from .session import SessionStore


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 1

    try:
        result = handle_command(args)
    except FalAPIError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1

    emit(result, as_json=getattr(args, "json", False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fal", description="Agent-agnostic fal operator engine.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    parser.add_argument("--session-dir", default=".fal/sessions", help="Session directory.")
    subparsers = parser.add_subparsers(dest="command")

    discover = subparsers.add_parser("discover", help="Discover and rank model candidates.")
    add_common_generation_args(discover, include_session=True)
    discover.add_argument("--query", help="Explicit search query.")
    discover.add_argument("--category", help="Explicit fal model category.")
    discover.add_argument("--limit", type=int, default=5, help="How many candidates to return.")

    schema = subparsers.add_parser("schema", help="Fetch the schema for a model.")
    schema.add_argument("--model", required=True, help="fal model endpoint ID.")

    price = subparsers.add_parser("price", help="Get pricing for one or more models.")
    price.add_argument("--model", action="append", required=True, help="Model endpoint ID. Repeatable.")
    price.add_argument("--units", type=float, help="Optional unit count for simple estimate.")

    upload = subparsers.add_parser("upload", help="Upload one or more files to fal storage.")
    upload.add_argument("files", nargs="+", help="Files to upload.")

    job = subparsers.add_parser("job", help="Inspect or control async fal jobs.")
    job.add_argument("action", choices=("status", "result", "cancel"))
    job.add_argument("--model", required=True, help="fal model endpoint ID.")
    job.add_argument("--request-id", required=True, help="fal request ID.")
    job.add_argument("--logs", action="store_true", help="Include logs on status checks.")

    run = subparsers.add_parser("run", help="Intent-first operator workflow.")
    add_common_generation_args(run, include_session=True)
    add_run_flags(run)

    probe = subparsers.add_parser("probe", help="Run a cheap exploratory sample.")
    add_common_generation_args(probe, include_session=True)
    add_run_flags(probe, include_probe_only=True)

    refine = subparsers.add_parser("refine", help="Update a session with feedback and rerun a probe.")
    add_common_generation_args(refine, include_session=True)
    add_run_flags(refine, include_probe_only=True)
    refine.add_argument("--feedback", required=True, help="Feedback to record before rerunning.")
    refine.add_argument(
        "--reconsider-model",
        action="store_true",
        help="Re-run discovery instead of staying on the currently selected model.",
    )

    final = subparsers.add_parser("final", help="Execute the final run from a session.")
    add_common_generation_args(final, include_session=True)
    final.add_argument("--yes", action="store_true", help="Bypass expensive-run confirmation.")
    final.add_argument("--confirm-expensive", action="store_true", help="Acknowledge the final run.")

    docs = subparsers.add_parser("docs", help="Search fal documentation.")
    docs.add_argument("--query", required=True, help="Search query for fal docs.")
    docs.add_argument("--limit", type=int, default=10, help="Max results to return.")

    return parser


def add_common_generation_args(parser: argparse.ArgumentParser, *, include_session: bool) -> None:
    parser.add_argument("--intent", help="Plain-language task intent.")
    parser.add_argument("--prompt", help="Prompt override or direct prompt.")
    parser.add_argument("--model", help="Pin a specific model.")
    parser.add_argument("--input-json", help="Explicit JSON input payload.")
    parser.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Override or inject an input field. Repeatable.",
    )
    parser.add_argument("--file", action="append", default=[], help="Input file. Repeatable.")
    parser.add_argument("--budget", type=float, help="Budget hint used for ranking and confirmation.")
    parser.add_argument("--max-candidates", type=int, default=5, help="How many candidates to consider.")
    if include_session:
        parser.add_argument("--session", help="Existing session ID or path.")


def add_run_flags(parser: argparse.ArgumentParser, *, include_probe_only: bool = False) -> None:
    parser.add_argument("--skip-discovery", action="store_true", help="Skip model discovery.")
    parser.add_argument("--skip-price", action="store_true", help="Skip pricing lookup.")
    parser.add_argument("--skip-probe", action="store_true", help="Skip the exploratory sample.")
    parser.add_argument("--no-refine", action="store_true", help="Record that no refinement loop is desired.")
    parser.add_argument("--yes", action="store_true", help="Bypass confirmation if the final run is expensive.")
    if include_probe_only:
        parser.add_argument(
            "--confirm-expensive",
            action="store_true",
            help="Proceed even if the selected model looks expensive for a probe.",
        )


def handle_command(args: argparse.Namespace) -> dict[str, Any]:
    store = SessionStore(Path(args.session_dir))

    if args.command == "schema":
        api = FalAPI()
        schema = api.get_model_schema(args.model)
        return {"ok": True, "command": "schema", "model": args.model, "schema": schema}

    if args.command == "docs":
        api = FalAPI()
        results = api.search_docs(args.query, limit=args.limit)
        return {"ok": True, "command": "docs", "query": args.query, "results": results}

    if args.command == "price":
        api = FalAPI()
        prices = api.get_pricing(args.model)
        return {
            "ok": True,
            "command": "price",
            "pricing": [_format_pricing_entry(entry, units=args.units) for entry in prices],
        }

    if args.command == "upload":
        api = FalAPI()
        uploads = [api.upload_file(path) for path in args.files]
        return {"ok": True, "command": "upload", "uploads": uploads}

    if args.command == "job":
        api = FalAPI()
        if args.action == "status":
            payload = api.check_job(args.model, args.request_id, logs=args.logs)
        elif args.action == "result":
            payload = api.get_job_result(args.model, args.request_id)
        else:
            payload = api.cancel_job(args.model, args.request_id)
        return {
            "ok": True,
            "command": "job",
            "action": args.action,
            "model": args.model,
            "request_id": args.request_id,
            "payload": payload,
        }

    if args.command == "discover":
        api = FalAPI()
        session = ensure_session(store, args, command="discover")
        uploads = ensure_uploads(api, session, args.file)
        profile = apply_profile(session, args.intent or args.query or args.prompt or "", args.file)
        query = args.query or profile.query
        category = args.category or profile.category
        candidates = discover_candidates(api, session, profile, query=query, category=category, limit=args.limit, budget=args.budget)
        path = store.save(session)
        return {
            "ok": True,
            "command": "discover",
            "session_id": session["session_id"],
            "session_path": str(path),
            "profile": asdict(profile),
            "uploads": uploads,
            "candidates": candidates[: args.limit],
        }

    if args.command in {"run", "probe", "refine", "final"}:
        api = FalAPI()
        session = ensure_session(store, args, command=args.command)
        if args.command == "refine":
            note = {
                "feedback": args.feedback,
                "reconsider_model": bool(args.reconsider_model),
                "at": session["updated_at"],
            }
            session["refinements"].append(note)
            if session.get("intent"):
                session["intent"] = f'{session["intent"]}\nRefinement feedback: {args.feedback}'
        profile = apply_profile(session, args.intent or session.get("intent") or args.prompt or "", args.file)
        ensure_uploads(api, session, args.file)
        plan = plan_execution(api, session, profile, args)
        if args.command == "final":
            result = execute_final(api, session, plan, args)
        elif args.command == "probe":
            result = execute_probe(api, session, plan, args)
        elif args.command == "refine":
            result = execute_probe(api, session, plan, args)
        else:
            result = execute_run(api, session, plan, args)
        path = store.save(session)
        result.update({"session_id": session["session_id"], "session_path": str(path), "profile": asdict(profile)})
        return result

    raise FalAPIError(f"Unknown command: {args.command}")


def ensure_session(store: SessionStore, args: argparse.Namespace, *, command: str) -> dict[str, Any]:
    if getattr(args, "session", None):
        session = store.load(args.session)
        session["last_command"] = command
        return session
    constraints = {
        "model": getattr(args, "model", None),
        "budget": getattr(args, "budget", None),
        "skip_discovery": getattr(args, "skip_discovery", False),
        "skip_price": getattr(args, "skip_price", False),
        "skip_probe": getattr(args, "skip_probe", False),
        "no_refine": getattr(args, "no_refine", False),
        "max_candidates": getattr(args, "max_candidates", None),
    }
    return store.create(intent=getattr(args, "intent", None), command=command, constraints=constraints)


def apply_profile(session: dict[str, Any], intent: str, files: list[str]) -> TaskProfile:
    profile = classify_task(intent or session.get("intent") or "", files)
    session["intent"] = intent or session.get("intent")
    session["task_profile"] = asdict(profile)
    return profile


def ensure_uploads(api: FalAPI, session: dict[str, Any], files: list[str]) -> list[dict[str, Any]]:
    existing_paths = {asset.get("path") for asset in session["assets"]}
    uploads: list[dict[str, Any]] = []
    for file_path in files:
        if file_path in existing_paths:
            continue
        upload = api.upload_file(file_path)
        session["assets"].append(upload)
        uploads.append(upload)
    return uploads


def discover_candidates(
    api: FalAPI,
    session: dict[str, Any],
    profile: TaskProfile,
    *,
    query: str,
    category: str | None,
    limit: int,
    budget: float | None,
) -> list[dict[str, Any]]:
    models = api.search_models(query=query, category=category, limit=max(limit, 3))
    if not models and category:
        models = api.search_models(category=category, limit=max(limit, 3))
    if not models and profile.keywords:
        for keyword in profile.keywords:
            models = api.search_models(query=keyword, category=category, limit=max(limit, 3))
            if models:
                break
    ranked = rank_candidates(models, profile, budget=budget)
    session["discovery"] = {"query": query, "category": category, "candidates": ranked}
    return ranked


def plan_execution(api: FalAPI, session: dict[str, Any], profile: TaskProfile, args: argparse.Namespace) -> dict[str, Any]:
    selected_model = args.model or session["selection"].get("model_id")
    if not selected_model and not getattr(args, "skip_discovery", False):
        candidates = discover_candidates(
            api,
            session,
            profile,
            query=profile.query,
            category=profile.category,
            limit=args.max_candidates,
            budget=args.budget,
        )
        if not candidates:
            raise FalAPIError("No candidate models found for the current intent.")
        selected = candidates[0]
        probe_candidate = choose_probe_candidate(candidates) or selected
        session["selection"] = {
            "model_id": selected.get("endpoint_id"),
            "probe_model_id": probe_candidate.get("endpoint_id"),
            "reason": selected.get("ranking_reasons", []),
        }
        selected_model = selected.get("endpoint_id")
    elif selected_model:
        session["selection"]["model_id"] = selected_model
        session["selection"]["probe_model_id"] = selected_model

    if not selected_model:
        raise FalAPIError("A model must be pinned with --model or discovered automatically.")

    candidates = session["discovery"].get("candidates", [])
    selected_candidate = next(
        (candidate for candidate in candidates if candidate.get("endpoint_id") == selected_model),
        {"endpoint_id": selected_model},
    )
    probe_model = session["selection"].get("probe_model_id") or selected_model
    probe_candidate = next(
        (candidate for candidate in candidates if candidate.get("endpoint_id") == probe_model),
        selected_candidate,
    )

    if not getattr(args, "skip_price", False):
        pricing = api.get_pricing(sorted({selected_model, probe_model}))
        session["pricing"]["snapshot"] = pricing
        for item in (selected_candidate, probe_candidate):
            match = next((entry for entry in pricing if entry.get("endpoint_id") == item.get("endpoint_id")), None)
            if match:
                item["pricing"] = match

    if selected_model not in session["schemas"]:
        try:
            session["schemas"][selected_model] = api.get_model_schema(selected_model)
        except FalAPIError as exc:
            session["notes"].append(f"schema lookup failed for {selected_model}: {exc}")

    if probe_model not in session["schemas"]:
        try:
            session["schemas"][probe_model] = api.get_model_schema(probe_model)
        except FalAPIError as exc:
            session["notes"].append(f"schema lookup failed for {probe_model}: {exc}")

    arguments = build_arguments(args, session["assets"], profile)
    final_arguments = dict(arguments)
    probe_arguments = reduce_for_probe(arguments, profile)

    return {
        "profile": profile,
        "selected_model": selected_model,
        "selected_candidate": selected_candidate,
        "probe_model": probe_model,
        "probe_candidate": probe_candidate,
        "arguments": final_arguments,
        "probe_arguments": probe_arguments,
    }


def build_arguments(args: argparse.Namespace, assets: list[dict[str, Any]], profile: TaskProfile) -> dict[str, Any]:
    arguments: dict[str, Any] = {}
    if args.input_json:
        try:
            payload = json.loads(args.input_json)
        except json.JSONDecodeError as exc:
            raise FalAPIError(f"--input-json must be valid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise FalAPIError("--input-json must decode to an object.")
        arguments.update(payload)

    for assignment in args.set:
        key, value = parse_assignment(assignment)
        arguments[key] = value

    prompt = args.prompt or args.intent
    if prompt:
        if profile.category == "text-to-speech":
            arguments.setdefault("text", prompt)
        elif profile.category != "speech-to-text" and "prompt" not in arguments:
            arguments["prompt"] = prompt

    mapped_assets = map_assets_to_arguments(assets, profile)
    for key, value in mapped_assets.items():
        arguments.setdefault(key, value)

    if profile.modality == "image" and "num_images" not in arguments:
        arguments["num_images"] = 1
    return arguments


def map_assets_to_arguments(assets: list[dict[str, Any]], profile: TaskProfile) -> dict[str, Any]:
    image_urls: list[str] = []
    video_urls: list[str] = []
    audio_urls: list[str] = []
    for asset in assets:
        url = asset.get("url")
        content_type = asset.get("content_type", "")
        if not url:
            continue
        if content_type.startswith("image/"):
            image_urls.append(url)
        elif content_type.startswith("video/"):
            video_urls.append(url)
        elif content_type.startswith("audio/"):
            audio_urls.append(url)

    mapped: dict[str, Any] = {}
    if image_urls:
        mapped["image_url"] = image_urls[0]
        mapped["image_urls"] = image_urls
    if video_urls:
        mapped["video_url"] = video_urls[0]
    if audio_urls:
        mapped["audio_url"] = audio_urls[0]
    if profile.modality == "vision" and image_urls:
        mapped["image_url"] = image_urls[0]
    return mapped


def reduce_for_probe(arguments: dict[str, Any], profile: TaskProfile) -> dict[str, Any]:
    probe = dict(arguments)
    if "num_images" in probe:
        probe["num_images"] = 1
    if "image_size" not in probe and profile.modality == "image":
        probe["image_size"] = "landscape_4_3"
    if "duration" in probe:
        try:
            duration = int(probe["duration"])
            probe["duration"] = str(min(duration, 3))
        except (TypeError, ValueError):
            pass
    if "resolution" in probe:
        probe["resolution"] = "720p"
    if "num_inference_steps" in probe:
        try:
            probe["num_inference_steps"] = max(4, int(probe["num_inference_steps"]) // 2)
        except (TypeError, ValueError):
            pass
    return probe


def execute_run(api: FalAPI, session: dict[str, Any], plan: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    payload: dict[str, Any] = {"ok": True, "command": "run"}
    if getattr(args, "skip_probe", False):
        session["stage"] = "planned"
        payload["stage"] = "planned"
        payload["message"] = "Discovery and pricing complete. Use `final` to execute the selected model."
        payload["selected_model"] = plan["selected_model"]
        payload["selected_pricing"] = extract_pricing(plan["selected_candidate"])
        return payload

    probe_result = execute_generation(
        api,
        plan["probe_model"],
        plan["probe_arguments"],
        plan["probe_candidate"],
        profile=plan["profile"],
        probe=True,
    )
    session["probe_runs"].append(probe_result)
    if probe_result["mode"] == "async":
        session["jobs"].append(_job_entry(probe_result))
    payload["probe"] = probe_result

    if probe_result["mode"] == "async":
        session["stage"] = "probe_pending"
        payload["stage"] = "probe_pending"
        payload["message"] = "Probe submitted asynchronously. Inspect it with `job` or continue after it completes."
        return payload

    if should_confirm_expensive_run(plan["selected_candidate"], budget=args.budget) and not args.yes:
        session["stage"] = "ready_for_final_confirmation"
        session["final_run"] = {
            "model_id": plan["selected_model"],
            "arguments": plan["arguments"],
            "confirmation_required": True,
        }
        payload["stage"] = "ready_for_final_confirmation"
        payload["message"] = (
            "Probe completed. The final run looks expensive, so confirmation is required. "
            "Run `final --session ... --confirm-expensive` or `final --session ... --yes` to continue."
        )
        payload["selected_model"] = plan["selected_model"]
        payload["selected_pricing"] = extract_pricing(plan["selected_candidate"])
        return payload

    final_result = execute_generation(
        api,
        plan["selected_model"],
        plan["arguments"],
        plan["selected_candidate"],
        profile=plan["profile"],
        probe=False,
    )
    session["final_run"] = final_result
    if final_result["mode"] == "async":
        session["jobs"].append(_job_entry(final_result))
    session["stage"] = "final_pending" if final_result["mode"] == "async" else "completed"
    payload["stage"] = session["stage"]
    payload["final"] = final_result
    return payload


def execute_probe(api: FalAPI, session: dict[str, Any], plan: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    if should_confirm_expensive_run(plan["probe_candidate"], budget=args.budget) and not (
        getattr(args, "yes", False) or getattr(args, "confirm_expensive", False)
    ):
        session["stage"] = "probe_confirmation_required"
        return {
            "ok": True,
            "command": args.command,
            "stage": session["stage"],
            "message": "The selected probe model looks expensive. Re-run with --confirm-expensive or choose another model.",
            "probe_model": plan["probe_model"],
            "probe_pricing": extract_pricing(plan["probe_candidate"]),
        }
    probe_result = execute_generation(
        api,
        plan["probe_model"],
        plan["probe_arguments"],
        plan["probe_candidate"],
        profile=plan["profile"],
        probe=True,
    )
    session["probe_runs"].append(probe_result)
    if probe_result["mode"] == "async":
        session["jobs"].append(_job_entry(probe_result))
    session["stage"] = "probe_pending" if probe_result["mode"] == "async" else "probe_complete"
    return {"ok": True, "command": args.command, "stage": session["stage"], "probe": probe_result}


def execute_final(api: FalAPI, session: dict[str, Any], plan: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    if should_confirm_expensive_run(plan["selected_candidate"], budget=args.budget) and not (
        args.yes or args.confirm_expensive
    ):
        session["stage"] = "ready_for_final_confirmation"
        return {
            "ok": True,
            "command": "final",
            "stage": session["stage"],
            "message": "The final run looks expensive. Re-run with --confirm-expensive or --yes to continue.",
            "selected_model": plan["selected_model"],
            "selected_pricing": extract_pricing(plan["selected_candidate"]),
        }
    final_result = execute_generation(
        api,
        plan["selected_model"],
        plan["arguments"],
        plan["selected_candidate"],
        profile=plan["profile"],
        probe=False,
    )
    session["final_run"] = final_result
    if final_result["mode"] == "async":
        session["jobs"].append(_job_entry(final_result))
    session["stage"] = "final_pending" if final_result["mode"] == "async" else "completed"
    return {"ok": True, "command": "final", "stage": session["stage"], "final": final_result}


def execute_generation(
    api: FalAPI,
    model_id: str,
    arguments: dict[str, Any],
    candidate: dict[str, Any],
    *,
    profile: TaskProfile,
    probe: bool,
) -> dict[str, Any]:
    if is_async_task(profile, arguments):
        response = api.submit_job(model_id, arguments)
        request_id = response.get("request_id")
        result = {
            "mode": "async",
            "kind": "probe" if probe else "final",
            "model_id": model_id,
            "arguments": arguments,
            "request_id": request_id,
            "status": response.get("status", "IN_QUEUE"),
            "pricing": extract_pricing(candidate),
            "response": response,
        }
    else:
        response = api.run_sync(model_id, arguments)
        result = {
            "mode": "sync",
            "kind": "probe" if probe else "final",
            "model_id": model_id,
            "arguments": arguments,
            "pricing": extract_pricing(candidate),
            "response": response,
        }
        if not has_media_output(response):
            result["assessment"] = "No obvious media output found. Consider refining or reconsidering the model."
    return result


def _job_entry(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "request_id": result.get("request_id"),
        "model_id": result.get("model_id"),
        "kind": result.get("kind"),
        "status": result.get("status"),
    }


def has_media_output(response: dict[str, Any]) -> bool:
    if not isinstance(response, dict):
        return False
    for key in ("images", "video", "audio_file", "data", "frame"):
        value = response.get(key)
        if value:
            return True
    return False


def emit(payload: dict[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return

    command = payload.get("command", "fal")
    print(f"Command: {command}")
    if payload.get("session_id"):
        print(f"Session: {payload['session_id']}")
    if payload.get("session_path"):
        print(f"Session file: {payload['session_path']}")
    if payload.get("stage"):
        print(f"Stage: {payload['stage']}")
    if payload.get("message"):
        print(payload["message"])

    if payload.get("results") and payload.get("command") == "docs":
        print("Documentation results:")
        for entry in payload["results"]:
            print(f"  {entry['title']}")
            print(f"    {entry['url']}")

    if payload.get("candidates"):
        print("Candidates:")
        for index, candidate in enumerate(payload["candidates"], start=1):
            pricing = extract_pricing(candidate)
            price = "unknown"
            if pricing["unit_price"] is not None:
                price = f"{pricing['unit_price']} {pricing['currency'] or 'USD'} / {pricing['unit'] or 'unit'}"
            reasons = "; ".join(candidate.get("ranking_reasons", [])[:2]) or "no reasons recorded"
            print(f"  {index}. {candidate.get('endpoint_id')} [{price}]")
            print(f"     {reasons}")

    if payload.get("pricing"):
        print("Pricing:")
        for entry in payload["pricing"]:
            line = f"  {entry['model_id']}: {entry['unit_price']} {entry['currency']} / {entry['unit']}"
            if entry.get("estimate") is not None:
                line += f" | estimate: {entry['estimate']}"
            print(line)

    for label in ("probe", "final"):
        result = payload.get(label)
        if result:
            print(f"{label.title()} model: {result['model_id']}")
            if result["mode"] == "async":
                print(f"  Async request: {result.get('request_id')}")
                print(f"  Status: {result.get('status')}")
            else:
                print("  Completed synchronously.")
            if result.get("assessment"):
                print(f"  Note: {result['assessment']}")

    if payload.get("uploads"):
        print("Uploads:")
        for upload in payload["uploads"]:
            print(f"  {upload['path']} -> {upload['url']}")


def parse_assignment(raw: str) -> tuple[str, Any]:
    if "=" not in raw:
        raise FalAPIError(f"Expected KEY=VALUE, got: {raw}")
    key, value = raw.split("=", 1)
    key = key.strip()
    if not key:
        raise FalAPIError(f"Assignment is missing a key: {raw}")
    return key, parse_value(value.strip())


def parse_value(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _format_pricing_entry(entry: dict[str, Any], *, units: float | None) -> dict[str, Any]:
    pricing = extract_pricing(entry)
    result = {
        "model_id": entry.get("endpoint_id"),
        "unit_price": pricing["unit_price"],
        "unit": pricing["unit"],
        "currency": pricing["currency"] or "USD",
    }
    if units is not None and pricing["unit_price"] is not None:
        result["estimate"] = round(pricing["unit_price"] * units, 4)
    return result
